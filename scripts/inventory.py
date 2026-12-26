from pathlib import Path
import hashlib,json,collections
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'site/data'
def uid(year,game,a):
    values=[year,game,a['outlet'],a['url'],bool(a.get('playerChoice')),a.get('country','')]
    if a.get('awardType') or a.get('ballotType'):
        values.append(a.get('awardType') or a.get('ballotType'))
    return hashlib.sha256(json.dumps(values,ensure_ascii=False).encode()).hexdigest()[:20]

def iter_awards(year,game):
    # Only truly identical rows use the occurrence number. Moving unrelated rows is safe.
    counts=collections.Counter()
    for a in game['awards']:
        key=uid(year,game['id'],a)
        counts[key]+=1
        yield (key if counts[key]==1 else f"{key}-{counts[key]}"),a
def inventory():
    tasks={}
    index=ROOT/'audit-index.json'
    history=json.loads(index.read_bytes()) if index.exists() else {}
    for f in sorted((DATA/'seasons').glob('*.json')):
        year=json.loads(f.read_bytes())
        rows=json.loads((DATA/f'rules-{f.stem}.json').read_bytes())
        for g in year['games']:
            for i,((k,a),r) in enumerate(zip(iter_awards(year['year'],g),rows[g['id']],strict=True)):
                assert a['outlet']==r['outlet'] and a['url']==r['url']
                assert k not in tasks and r.get('id',k)==k, (f.name,k)
                tasks[k]=dict({**history.get(k,{}),**r},id=k,gameId=g['id'],index=i,scope=year['scope'],playerFlag=a.get('playerChoice'))
    return tasks
if __name__=='__main__':
    tasks=inventory()
    (ROOT/'inventory.json').write_text(json.dumps(tasks,ensure_ascii=False,indent=1),encoding='utf8')
    print(len(tasks),collections.Counter(t['url'] for t in tasks.values()).most_common(14))
