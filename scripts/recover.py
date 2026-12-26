from collect import *
from bs4 import NavigableString
import unicodedata
def norm(s):
    return re.sub('[\\W_]+','',unicodedata.normalize('NFKC',s).casefold())
def key(s):
    s=re.sub(r'\s*\(timestamp.{0,24}\)$','',s,flags=re.I)
    return re.sub(r"readers?choice$","",norm(s))
def links(src):
    if not path(src,'.html.gz').exists():return []
    b=BeautifulSoup(gzip.decompress(path(src,'.html.gz').read_bytes()),'html.parser').select_one('.post-body')
    if not b:return []
    out=[]
    for a in b.select('a[href]'):
        name=a.get_text(' ',strip=True)
        href=a['href']
        url=re.sub(r'^https?://web.archive.org/web/[0-9a-z_]+/','',href)
        if not name or not url.startswith(('https://','http://')):continue
        tail=''
        for sibling in a.next_siblings:
            if getattr(sibling,'name',None) in ('br','a') or len(tail)>140:break
            tail+=str(sibling) if isinstance(sibling,NavigableString) else sibling.get_text(' ',strip=True)
        out.append(dict(label=name,link=url,archive=href,line=tail[:200]))
    return out
def recover(tasks):
    grouped={}
    matches={}
    missing=collections.Counter()
    for k,r in tasks.items():
        u=r['url']
        if 'www.gameawards.net/' not in u:continue
        if u not in grouped:grouped[u]=links(u)
        candidates=[i for i in grouped[u] if key(i['label'])==key(r['outlet'])]
        title=[i for i in candidates if norm(r['game']) in norm(i['line'])]
        candidates=title or candidates
        if len(candidates)>1:
            bylabel=[i for i in candidates if norm(r['outlet'])==norm(i['label'])]
            if bylabel:candidates=bylabel
        if len(candidates)>1:
            byflag=[i for i in candidates if ('readerschoice' in norm(i['label']+i['line']))==bool(r['playerFlag'])]
            if byflag:candidates=byflag
        if len(set(i['link'] for i in candidates))==1:
            matches[k]=dict(candidates[0],titleMatched=bool(title))
        else:missing[r['year']]+=1
    print('Recovered',len(matches),'not resolved',missing,'title match',sum(i['titleMatched'] for i in matches.values()))
    return matches
if __name__=='__main__':
    tasks=json.loads((ROOT/'inventory.json').read_bytes())
    matches=recover(tasks)
    (ROOT/'resolved.json').write_text(json.dumps(matches,ensure_ascii=False),encoding='utf8')
    if '--run' in sys.argv:
        raise SystemExit('Bulk annual requests are retired. Use scripts/probe.py for new ballots.')
