from collect import *
tasks=json.loads((ROOT/'inventory.json').read_bytes())
matches=json.loads((ROOT/'resolved.json').read_bytes())
urls=[]
for k,r in tasks.items():
    a=matches.get(k,{})
    src=a.get('link',r['url'])
    state=cached(src)
    if state.get('status') in ('404','410','502','503','504','short','ProxyError','ReadTimeout','ConnectionError','SSLError','ConnectTimeout') and 'web.archive.org' not in src:
        if not re.search(r'(youtube\.com|youtu\.be|instagram\.com|twitter\.com|x\.com/|facebook\.com|spotify\.com)',src):
            urls.append((k,a.get('archive','https://web.archive.org/web/'+str(r['year']+1)+'0301/'+src)))
print('Archive candidates',len(urls),flush=True)
(ROOT/'fallback.json').write_text(json.dumps(dict(urls)),encoding='utf8')
print("Offline only. See scripts/probe.py for new ballots.")
