"""Evidence is keyed by the actual award, never by the host alone."""
from collections import Counter
import json,re,unicodedata
from inventory import iter_awards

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
                       reason='新增记录，尚未核实当届规则',quote=None,evidence=None)
                # Keep diagnostics in the internal index so phones only download presentation data.
                r.update({f:stub[f] for f in ('original','prior','reason') if f in stub})
                rule=decisions.get(k)
                if rule:
                    if rule['year']!=year or rule['outlet']!=name or rule['url']!=source or rule['game']!=game['title']:
                        raise ValueError('Evidence mismatch: '+k)
                    r.update(rule)
                    if rule.get('verified'):
                        r.update(status='verified',reason=None)
                r['category']=r['verified'] or r.get('prior') or old
                totals[r['category']]+=1
                entries.append(r)
            assert len(entries)==game['wins']
        write(data/f"rules-{season['scope']}-{year}.json",rows)
        report[year]=totals
    return report
