import re
from collections import Counter
from datetime import date
from pathlib import Path
import json
def review(records,legacy,data,write):
    evidence=json.loads((data.parent.parent/'rules.json').read_bytes())
    report={}
    for season in records:
        year=season['year']
        rows={}
        before=Counter()
        after=Counter()
        for game in season['games']:
            entries=rows[game['id']]=[]
            for a in game['awards']:
                old=legacy(a,year)
                source=a['url']
                name=a['outlet']
                match=re.search(r'\(([A-Z]{2})\)',name)
                r=dict(outlet=name,country=a.get('country') or (match[1] if match else None),year=year,
                       award=name,game=game['title'],original=old,verified=None,voters=None,method=None,
                       weight=None,summary=None,url=source,checked=None,status='pending',basis=None,confidence=None)
                for rule in evidence:
                    if (year,name,source,game['title'])==tuple(rule[k] for k in ('year','outlet','url','game')):
                        r.update(rule,status='verified',confidence=rule.get('confidence','high'))
                r['category']=r['verified'] or old
                before[old]+=1
                after[r['category']]+=1
                entries.append(r)
            assert len(entries)==game['wins']
        write(data/f"rules-{season['scope']}-{year}.json",rows)
        report[year]=[before,after]
    return report
