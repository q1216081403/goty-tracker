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
    for key,entry in registry['rules'].items():
        ref=decisions.get(entry['sourceId'],{})
        if not ref.get('verified') or entry['category']!=ref['verified'] or any(ref[field]!=entry[field] for field in ('quote','evidence','checked','year','method','voters')):
            raise ValueError('Stale rule reference, compile catalog before syncing: '+key)
    audit=json.loads((base/'audit-index.json').read_bytes())
    report={}
    for season in records:
        protect(season,decisions)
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
                       reason='暂无可匹配的评选规则，沿用原分类',quote=None,evidence=None)
                r['ruleKey']=key_for({**a,'country':r['country']},year,k,registry)
                if a.get('awardType') or a.get('ballotType'):
                    r['awardType']=a.get('awardType') or a['ballotType']
                # Keep diagnostics in the internal index so phones only download presentation data.
                r.update({f:stub[f] for f in ('original','prior','reason') if f in stub})
                rule=decisions.get(k)
                if rule:
                    if rule['year']!=year or rule['outlet']!=name or rule['url']!=source or rule['game']!=game['title']:
                        raise ValueError('Evidence mismatch: '+k)
                    if k not in registry.get('sharedEvidence',{}):
                        r.update(rule)
                    if rule.get('verified') and k not in registry.get('sharedEvidence',{}):
                        r.update(status='verified',reason=None)
                resolve(r,registry)
                if r['status']=='pending' and not r['ruleKey'] and not rule:
                    r['reason']='同名奖项存在多种评选方式，无法确认此记录所属分项。'
                r['category']=r['verified'] or r.get('inherited') or r.get('prior') or old
                if r['category'] not in ('media','developer','player'):raise ValueError('Invalid award classification')
                totals[r['category']]+=1
                entries.append(r)
            assert len(entries)==game['wins']
        write(data/f"rules-{season['scope']}-{year}.json",rows)
        report[year]=totals
    return report
