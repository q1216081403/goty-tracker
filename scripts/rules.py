"""Evidence is keyed by the actual award, never by the host alone."""
from collections import Counter
import json,re,unicodedata
from inventory import iter_awards
from mechanisms import catalog,key_for,resolve

def bindings(root):
    entries=json.loads((root/'rules.json').read_bytes())
    rules={}
    for r in entries:
        key=r['id']
        if key in rules:
            raise ValueError('Multiple decisions for '+key)
        if r.get('verified'):
            if r['verified'] not in ('media','developer','player') or not all(
                r.get(x) for x in ('award','voters','method','basis','summary','evidence','quote','checked','confidence')
            ):
                raise ValueError('Incomplete verification: '+key)
        rules[key]=r
    return rules

def protect(record,decisions):
    year=record['year']
    present={k for game in record['games'] for k,a in iter_awards(year,game)}
    missing=[key for key,r in decisions.items() if r.get('verified') and r['year']==year and key not in present]
    if missing:
        raise ValueError(f'Previously checked awards no longer match: {missing[:4]}')

def review(records,legacy,data,write):
    base=data.parent.parent
    decisions=bindings(base)
    registry=catalog(base)
    independent=json.loads((base/'mechanism-evidence.json').read_bytes())
    if set(independent)!={k for k,r in registry['rules'].items() if not r['directIds']}:
        raise ValueError('Mechanism-only source set differs from the published library')
    if {uid for row in registry['rules'].values() for uid in row['directIds']} != set(decisions):
        raise ValueError('Direct evidence missing from the published library')
    for key,entry in registry['rules'].items():
        ref=decisions.get(entry['sourceId'],{}) if entry['directIds'] else independent[key]
        if not entry['directIds'] and (ref['sourceKind']!='mechanism' or not ref['id'].startswith('mechanism-')):
            raise ValueError('Mechanism evidence cannot verify an individual award')
        if ref['id']!=entry['sourceId'] or ref['ruleKey']!=key or not ref['checked'] or not ref['evidence'] or not ref['quote']:
            raise ValueError('Mismatched review source: '+key)
        for uid in entry['directIds']:
            if decisions[uid]['ruleKey']!=key or decisions[uid]['verified']!=entry['category']:
                raise ValueError('Direct evidence disagrees with the published library: '+uid)
        if not ref.get('verified') or entry['category']!=ref['verified'] or any(ref[field]!=entry[field] for field in ('quote','evidence','checked','year','method','voters')):
            raise ValueError('Stale rule reference, compile catalog before syncing: '+key)
    annual=registry['annual']
    held=registry['heldEvidence']
    if set(annual)&set(held):raise ValueError('Conflicting annual evidence')
    audit=json.loads((base/'audit-index.json').read_bytes())
    report={}
    for season in records:
        protect(season,decisions)
        protect(season,annual)
        year=season['year']
        rows={}
        totals=Counter()
        for game in season['games']:
            entries=rows[game['id']]=[]
            for k,a in iter_awards(year,game):
                source=a['url']
                name=a['outlet']
                match=re.search(r'(?:\(|, )([A-Z]{2}|UAE|EUS|Middle East|Benelux)(?:\)|$)',unicodedata.normalize('NFKC',name))
                stub=audit.get(k,{})
                old=stub.get('original') or legacy(a,year)
                r=dict(id=k,outlet=name,country=a.get('country') or (match[1] if match else None),year=year,
                       award=name,game=game['title'],original=old,verified=None,voters=None,method=None,
                       weight=None,summary=None,url=source,checked=None,status='pending',basis=None,confidence=None,
                       reason='评选机制尚待核实，仅计入获奖总数。',quote=None,evidence=None)
                r['ruleKey']=key_for({**a,'country':r['country']},year,k,registry)
                if a.get('awardType') or a.get('ballotType'):
                    r['awardType']=a.get('awardType') or a['ballotType']
                # Keep diagnostics in the internal index so phones only download presentation data.
                r.update({f:stub[f] for f in ('original','prior') if f in stub})
                rule=decisions.get(k)
                if k in annual:
                    exact=annual[k]
                    if any(exact[f]!=r[f] for f in ('game','year','outlet')) or not all(
                        exact.get(f) for f in ('verified','checked','evidence','quote','voters','method','summary')):
                        raise ValueError('Incomplete or misplaced annual decision: '+k)
                    r.update(exact,status='verified',reason=None,annualEvidence=True)
                elif rule and k not in held:
                    if rule['year']!=year or rule['outlet']!=name or rule['url']!=source or rule['game']!=game['title']:
                        raise ValueError('Evidence mismatch: '+k)
                    if r['ruleKey']!=rule['ruleKey']:
                        raise ValueError('Direct ballot key differs from the frozen UID: '+k)
                    r.update(rule)
                    r.update(status='verified',reason=None)
                if k not in held:resolve(r,registry)
                r['country']=registry.get('countryLabels',{}).get(k,r['country'])
                if r['status']=='inherited':
                    proof=registry.get('bindingEvidence',{}).get(k)
                    if proof:
                        if proof['key']!=r['ruleKey']:
                            raise ValueError('Wrong targeted ballot: '+k)
                        r['bindingBasis']=proof['basis']
                        r['links']=list(dict.fromkeys([*r.get('links',[]),*proof['links']]))
                if r['status']=='pending' and not r['ruleKey'] and not rule:
                    r['reason']='同名奖项存在多种评选方式，无法确认此记录所属分项。'
                # Evidence always takes precedence. Projections never produce evidence or rules.
                r['category']=r['verified'] or r.get('inherited')
                if r['status']=='pending':
                    fallback=registry.get('provisional',{}).get(k)
                    if fallback is not None:
                        if set(fallback)!={'category','status','reason'} or fallback['status'] not in ('pending','historical','preliminary'):
                            raise ValueError('Invalid provisional record: '+k)
                        r.update(fallback)
                    elif a.get('playerChoice') or (r['ruleKey'] or '').endswith('/audience'):
                        r.update(status='preliminary',category='player',reason='原始记录标示为读者或玩家选择，待核实。')
                    elif (r['ruleKey'] or '').endswith(('/editorial','/critics')):
                        r.update(status='preliminary',category='media',reason='原始记录标示为编辑或评论者选择，待核实。')
                if r['status']=='pending':
                    if r['category'] is not None:raise ValueError('Pending record was classified')
                elif r['category'] not in ('media','developer','player'):
                    raise ValueError('Invalid award classification')
                totals[r['status']]+=1
                entries.append(r)
            assert len(entries)==game['wins']
        write(data/f"rules-{season['scope']}-{year}.json",rows)
        report[year]=totals
    return report
