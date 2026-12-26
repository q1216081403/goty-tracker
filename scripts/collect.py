"""Public web evidence collector. No login, Javascript, challenge handling or proxy changes."""
from pathlib import Path
import sys,json,time,threading,hashlib,re,ipaddress,socket,gzip,collections,os
from urllib.parse import urljoin,urlsplit,urldefrag
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor,as_completed

ROOT=Path(__file__).resolve().parents[1]
C=ROOT/'private_cache'
C.mkdir(exist_ok=True)
agent='RiftGOTYTracker/1.0'
locks=collections.defaultdict(threading.Lock)
delay={}
policies={}
local=threading.local()
RULE_LINK=re.compile(r'vot(?:ing|e)|ballot|judg(?:ing|es)|jury|methodolog|selection process|how we (?:pick|chose)|awards? rules|votez|règlement|votación|regulamento|votazione|abstimmung|голосован|投票|審査|评选|평가|투표',re.I)
def rule_pages(doc,src):
    links=[]
    for tag in doc.select('a[href]'):
        href=tag['href']
        if not RULE_LINK.search(tag.get_text(' ',strip=True)+' '+href):continue
        try:
            u=urldefrag(urljoin(src,href))[0]
            p=urlsplit(u)
            if p.scheme not in ('http','https') or p.username or p.hostname!=urlsplit(src).hostname:continue
            if p.query or u==src or re.search(r'/vote/?$|/submit|/login|/logout',p.path,re.I):continue
            if u not in links:links.append(u)
        except ValueError:continue
        if len(links)>=6:break
    return links
def path(u,ext='.json'):
    return C/(hashlib.sha256(u.encode()).hexdigest()+ext)
def cached(u):
    try:return json.loads(path(u).read_bytes())
    except (OSError,ValueError):return {}
def save(p,raw):
    tmp=p.with_suffix('.tmp'+str(threading.get_ident()))
    tmp.write_bytes(raw)
    os.replace(tmp,p)
def safe(u):
    p=urlsplit(u)
    h=p.hostname
    if p.scheme not in ('http','https') or p.port not in (80,443,None) or p.username or not h or '.' not in h or '\\' in p.netloc or '%' in p.netloc:raise ValueError('unsafe URL')
    if not all(ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(h,443)):raise ValueError('private')
    return p
def request(u,limit):
    if not hasattr(local,'s'):local.s=requests.Session()
    with local.s.get(u,headers={'User-Agent':agent,'Accept':'text/html,text/plain,application/xhtml+xml'},timeout=(4,8),allow_redirects=False,stream=True) as r:
        if r.is_redirect:return r.status_code,urljoin(u,r.headers['Location']),b''
        if r.status_code!=200:return r.status_code,'',b''
        if not any(t in r.headers.get('Content-Type','').lower() for t in ('html','text','xml')):return 415,'',b''
        data=bytearray()
        start=time.monotonic()
        for chunk in r.iter_content(65536):
            data.extend(chunk)
            if len(data)>=limit or time.monotonic()-start>15:break
        return 200,r.encoding,bytes(data)
def robots(origin):
    u=origin+'/robots.txt'
    for i in range(5):
        safe(u)
        code,other,data=request(u,550000)
        if code in (301,302,307,308):
            u=other
            continue
        if code not in (200,404,410):return None
        r=RobotFileParser()
        r.parse(data.decode('utf-8-sig','ignore').splitlines())
        return r
def fetch(u,redirect_allowed=None):
    for i in range(6):
        p=safe(u)
        host=p.hostname
        origin=p.scheme+'://'+p.netloc
        with locks[host]:
            if origin not in policies:
                policies[origin]=None
                policies[origin]=robots(origin)
            r=policies[origin]
            if not r:return 'robots-unavailable',u,b'',None
            if not r.can_fetch(agent,u):return 'robots-disallow',u,b'',None
            wait=delay.get(host,0)-time.monotonic()
            if wait>8:return 'deferred',u,b'',None
            if wait>0:time.sleep(wait)
            rate=r.request_rate(agent)
            delay[host]=time.monotonic()+max(1.4,r.crawl_delay(agent) or 0,rate.seconds/rate.requests if rate and rate.requests else 0)
            code,other,data=request(u,2400000)
            if code==429:delay[host]=time.monotonic()+3600
        if code in (301,302,303,307,308):
            if redirect_allowed is not None and not redirect_allowed(other):
                return 'already-visited',other,b'',None
            u=other
            continue
        return str(code),u,data,other
    return 'redirect',u,b'',None
def collect(u,retry=False,redirect_allowed=None):
    old=cached(u)
    if old and not (retry and old['status'] in ('Timeout','ReadTimeout','ConnectTimeout','ConnectionError','502','503','504','deferred','robots-unavailable')):return old
    result=dict(url=u,at=int(time.time()),attempts=old.get('attempts',0)+1)
    try:
        code,final,body,enc=fetch(u,redirect_allowed)
        result.update(status=code,final=final)
        if code=='200':
            if 'web.archive.org/web/' in u:save(path(u,'.html.gz'),gzip.compress(body))
            soup=BeautifulSoup(body,'html.parser',from_encoding=enc if enc and enc.lower()!='iso-8859-1' else None)
            title=soup.title.get_text(strip=True)[:250] if soup.title else ''
            result.update(title=title,lang=(soup.html or {}).get('lang',''))
            if re.search('just a moment|attention required|access denied|security check|captcha|403 forbidden|enable javascript to continue',title,re.I):
                result['status']='challenge'
            else:
                result['rulePages']=rule_pages(soup,final)
                for tag in soup.select('nav,header,footer,aside,script,style,form,noscript,iframe'):tag.decompose()
                article=soup.select_one('.post-body') or soup.select_one('main') or soup.body or soup
                text='\n'.join(re.sub(r'\s+',' ',p.get_text(' ',strip=True)) for p in article.find_all(['h1','h2','h3','h4','p','li','blockquote','td']))
                alltext=article.get_text(' ',strip=True)
                if len(text)<200 or len(alltext)>len(text)*1.15:text=alltext
                text=text[:240000]
                result.update(size=len(text),digest=hashlib.sha256(text.encode()).hexdigest())
                save(path(u,'.txt.gz'),gzip.compress(text.encode()))
                if len(text.strip())<80:result['status']='short'
    except Exception as e:result['status']=type(e).__name__
    save(path(u),json.dumps(result,ensure_ascii=False).encode())
    return result
def run(urls,workers=24,retry=False):
    hosts=collections.defaultdict(list)
    for u in dict.fromkeys(urls):hosts[urlsplit(u).hostname].append(u)
    urls=[v[i] for i in range(max(map(len,hosts.values()),default=0)) for v in hosts.values() if i<len(v)]
    stats=collections.Counter()
    with ThreadPoolExecutor(workers) as pool:
        jobs=[pool.submit(collect,u,retry) for u in urls]
        for n,j in enumerate(as_completed(jobs),1):
            stats[j.result()['status']]+=1
            if n%250==0:print(n,stats.most_common(4),flush=True)
    print(stats)
if __name__=='__main__':
    raise SystemExit('Run scripts/probe.py to discover new ballots without revisiting known sources.')
