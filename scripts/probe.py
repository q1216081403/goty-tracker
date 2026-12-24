import requests,glob,json,sys,re,time,socket,ipaddress
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from bs4 import BeautifulSoup
cache=Path('review.json')
seen=json.loads(cache.read_bytes()) if cache.exists() else {}
hosts={}
for f in glob.glob('site/data/seasons/*.json'):
 for g in json.load(open(f,encoding='utf8'))['games']:
  for a in g['awards']:
   u=a['url']
   if u.startswith(('https://','http://')) and time.time()-seen.get(u,{}).get('at',0)> (2592000 if seen.get(u,{}).get('sample') else 604800):
    hosts.setdefault(u.split('/',3)[2],set()).add(u)
def get(u):
 r=requests.get(u,headers={'User-Agent':'RiftGOTYTracker/1.0'},timeout=5,allow_redirects=False,stream=True)
 with r:
  if r.status_code!=200:return r.status_code,''
  return 200,r.raw.read(900000,decode_content=True).decode('utf8','ignore')
def visit(pair):
 if time.time()>end:return
 host,urls=pair
 def log(u,msg,s=''):seen[u]=dict(at=int(time.time()),status=str(msg),sample=s)
 try:
  if not re.fullmatch('[A-Za-z0-9.-]+',host) or not all(ipaddress.ip_address(x[4][0]).is_global for x in socket.getaddrinfo(host,443)):raise ValueError()
  code,txt=get('https://'+host+'/robots.txt')
  if code not in (200,404):raise ValueError()
  rp=RobotFileParser()
  rp.parse(txt.splitlines())
 except Exception:
  for u in urls:log(u,'robots/network')
  return
 for u in sorted(urls):
  if time.time()>end:return
  if not rp.can_fetch('RiftGOTYTracker',u):log(u,'robots');continue
  try:
   code,txt=get(u)
   body=BeautifulSoup(txt,'html.parser').get_text(' ',strip=True)
   m=re.search(r'.{0,65}(?:voted by|our editors|staff voted|readers voted|votes? cast by|jury composed|投票|選考|votado por|redacción|rédaction|Redaktion|votação|심사위원).{0,105}',body,re.I)
   log(u,code,m[0] if m else '')
  except Exception:log(u,'network/parse')
  delay=max(1,rp.crawl_delay('RiftGOTYTracker') or 0)
  if time.time()+delay>end:return
  time.sleep(delay)
end=time.time()+int(sys.argv[1])
with ThreadPoolExecutor(16) as pool:
 for i,_ in enumerate(pool.map(visit,sorted(hosts.items(),key=lambda p:len(p[1])))):
  if i%100==0:cache.write_text(json.dumps(seen.copy()),encoding='utf8')
cache.write_text(json.dumps(seen),encoding='utf8')
print(len(seen))
