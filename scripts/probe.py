"""Check new sources and re-check saved evidence. Review hits are never decisions."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
import sys,json,time,re,unicodedata
from collect import collect,save,ROOT
from scan import patterns,textof
from inventory import inventory

def flat(s):
    return re.sub(r'[\W_]+','',unicodedata.normalize('NFKC',s).casefold())

def audit(r,old,now):
    u=r.get('evidence') or r.get('candidate') or r['url']
    source=collect(u)
    doc=textof(u) if source['status']=='200' else ''
    key=flat(doc)
    quote=r.get('quote')
    match=bool(quote and flat(quote) in key)
    found={}
    for cat,rx in patterns.items():
        m=rx.search(doc)
        if m:
            found[cat]=doc[m.start():m.end()][:90]
    related=[]
    if not match:
        # Follow informational pages only. A name, snippet or keyword cannot decide a ballot.
        links=source.get('rulePages',[])
        if links:
            i=(2*old.get('attempts',0))%len(links)
            for link in (links[i:]+links[:i])[:2]:
                page=collect(link)
                body=textof(link) if page['status']=='200' else ''
                related.append(dict(url=link,status=page['status'],digest=page.get('digest'),
                    season=str(r['year']) in body,signals=[k for k,p in patterns.items() if p.search(body)]))
    changes=bool(old.get('digest') and source.get('digest') and old['digest']!=source['digest'])
    record=dict(id=r['id'],year=r['year'],outlet=r['outlet'],game=r['game'],url=u,
        fetched=source['status'],at=now,attempts=old.get('attempts',0)+1,
        digest=source.get('digest') or old.get('digest'),category=r['category'],
        signals=found,yearFound=str(r['year']) in doc,gameFound=flat(r['game']) in key,
        verifiedQuoteFound=match,contentChanged=changes,related=related)
    if r.get('verified'):
        record['state']='evidence-seen' if match and not changes else 'check-evidence'
        if match:record['lastSeen']=now
        elif old.get('lastSeen'):record['lastSeen']=old['lastSeen']
    else:
        signals=set(found).union(*(set(x['signals']) for x in related if x['season']))
        record['state']='mixed-signals' if len(signals)>1 else 'candidate' if signals else 'pending'
    days=30 if match else 7 if doc else min(14,2**min(record['attempts']-1,4))
    record['next']=now+days*86400
    return record

def main(seconds):
    file=ROOT/'review.json'
    seen=json.loads(file.read_bytes()) if file.exists() else {}
    now=int(time.time())
    end=time.monotonic()+seconds
    jobs=inventory()
    def priority(r):
        return (bool(r.get('attempted')),not bool(r.get('verified')),seen.get(r['id'],{}).get('next',0),-r['year'])
    todo=sorted([r for k,r in jobs.items() if seen.get(k,{}).get('next',0)<=now],key=priority)
    def handle(r):
        if time.monotonic()>=end:return
        return audit(r,seen.get(r['id'],{}),now)
    count=0
    with ThreadPoolExecutor(8) as pool:
        for fut in as_completed([pool.submit(handle,r) for r in todo[:100]]):
            x=fut.result()
            if x:
                seen[x['id']]=x
                count+=1
                if count%10==0:save(file,json.dumps(seen,ensure_ascii=False).encode())
    save(file,json.dumps(seen,ensure_ascii=False).encode())
    print('checked',count,'of',len(todo),'due',Counter(x['state'] for x in seen.values()))
if __name__=='__main__':
    main(int(sys.argv[1]) if len(sys.argv)>1 else 45)
