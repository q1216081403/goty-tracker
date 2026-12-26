"""One discovery attempt for a new outlet and ballot. Never revisit an existing mechanism."""
from urllib.parse import urldefrag,urlsplit,parse_qsl,urlencode
import json,time,sys
from inventory import inventory,ROOT
from sync import write
from collect import collect
from scan import patterns,textof
from mechanisms import catalog

def url_id(url):
    if not url:return ''
    try:
        p=urlsplit(url)
        if p.scheme not in ('http','https'):return urldefrag(url)[0]
        query=[(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True)
               if not k.lower().startswith('utm_') and k.lower() not in ('fbclid','gclid','si')]
        host=p.netloc.lower()
        if host=='youtu.be':return 'youtube:'+p.path.strip('/')
        if host in ('youtube.com','www.youtube.com','m.youtube.com') and p.path=='/watch' and 'v' in dict(query):
            return 'youtube:'+dict(query)['v']
        return host+p.path.rstrip('/')+('?'+urlencode(query) if query else '')
    except ValueError:return url

def plan(records,registry,ledger):
    known=set(registry['rules'])|set(ledger)
    urls={url_id(u) for x in ledger.values() for u in x.get('urls',[])}
    pending={}
    for r in records:
        key=r.get('ruleKey')
        if not key:continue
        if r.get('tries') or r.get('investigated') or r.get('searched') or r['status']!='pending':
            known.add(key)
            for u in [r.get('url'),r.get('candidate'),r.get('archive'),r.get('evidence'),*r.get('links',[]),*r.get('altURLs',[]),*r.get('searchPages',[])]:
                if u:urls.add(url_id(u))
        else:
            pending.setdefault(key,[]).append(r)
    jobs={}
    for key,options in sorted(pending.items()):
        if key in known:continue
        eligible=[x for x in options if x.get('url','').startswith(('http://','https://'))]
        if eligible:
            jobs[key]=max(eligible,key=lambda x:(url_id(x['url']) not in urls,x['year'],x['id']))
    return jobs,urls

def run(records,registry,file,seconds):
    ledger=json.loads(file.read_bytes()) if file.exists() else {}
    jobs,visited=plan(records,registry,ledger)
    end=time.monotonic()+seconds
    for key,r in jobs.items():
        if time.monotonic()>=end:break
        url=r['url']
        row={'record':r['id'],'at':int(time.time()),'state':'pending','urls':[],'pages':[]}
        ledger[key]=row
        candidates=[url]
        for u in candidates:
            if url_id(u) in visited or time.monotonic()>=end:continue
            visited.add(url_id(u))
            row['urls'].append(u)
            write(file,ledger)
            request_urls={u}
            def redirect(next_url):
                if next_url in request_urls:return False
                request_urls.add(next_url)
                norm=url_id(next_url)
                if norm==url_id(u) and next_url!=u:
                    # HTTP to HTTPS or adding a trailing slash during this same request.
                    return True
                if norm in visited:return False
                visited.add(norm)
                row['urls'].append(next_url)
                write(file,ledger)
                return True
            source=collect(u,redirect_allowed=redirect)
            doc=textof(u) if source['status']=='200' else ''
            found=[c for c,rx in patterns.items() if rx.search(doc)]
            row['pages'].append({'status':source['status'],'digest':source.get('digest'),'signals':found})
            if u==url:
                candidates.extend([l for l in source.get('rulePages',[]) if url_id(l) not in visited][:2])
        if not row['urls']:row['state']='already-visited'
        else:
            signals={signal for p in row['pages'] for signal in p['signals']}
            row['state']='mixed-signals' if len(signals)>1 else 'candidate' if signals else 'pending'
        write(file,ledger)
    if not file.exists():write(file,ledger)
    print('unseen mechanisms',len(jobs),'ledger',len(ledger),'new requests',sum(len(ledger[k]['urls']) for k in jobs if k in ledger))
    return ledger
if __name__=='__main__':
    run(inventory().values(),catalog(),ROOT/'discovery.json',int(sys.argv[1]) if len(sys.argv)>1 else 45)
