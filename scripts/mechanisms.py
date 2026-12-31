"""Outlet edition and ballot identity, separate from the classification and the award year."""
import json,re,unicodedata
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def fold(s):
    s=unicodedata.normalize('NFKD',s.casefold())
    return ''.join(c for c in s if c.isalnum())
REGIONS={}
for entry in '''GB United Kingdom|US United States|JP Japan|BR Brazil|AU Australia|CA Canada|HU Hungary|IT Italy|IL Israel|SE Sweden|DE Germany|AT Austria|BE Belgium|NL Netherlands|FR France|FI Finland|ES Spain|PL Poland|KR South Korea|RU Russia|CZ Czechia|PT Portugal|UA Ukraine|GR Greece|IS Iceland|CL Chile|CN China|CH Switzerland|RO Romania|HR Croatia|SK Slovakia|IE Ireland|CO Colombia|IR Iran|IN India|ID Indonesia|ZA South Africa|MX Mexico|PH Philippines|VN Vietnam|TR Turkey|DK Denmark|NO Norway|NZ New Zealand|AR Argentina|PE Peru|VE Venezuela|MY Malaysia|TW Taiwan|CR Costa Rica|AE United Arab Emirates|LT Lithuania|TH Thailand|PR Puerto Rico|LU Luxembourg|SI Slovenia|DO Dominican Republic|KW Kuwait|SG Singapore|DZ Algeria|SA Saudi Arabia|MT Malta|HK Hong Kong|PY Paraguay|BG Bulgaria|BD Bangladesh|GT Guatemala|EG Egypt|BY Belarus|KE Kenya|MG Madagascar|MA Morocco|PK Pakistan|SV El Salvador|EE Estonia|MN Mongolia|GE Georgia|OM Oman'''.split('|'):
    code,name=entry.split(' ',1)
    REGIONS[fold(name)]=code
REGIONS.update(uk='GB',uae='AE',benelux='BENELUX',middleeast='MENA',unknown='XX')
READER=re.compile(r"\b(?:readers?|readrs|players?|users?|peoples?|public|fans?|community|gamers?|audience)(?:['’´]?s?)?\s*(?:choice|vote|voice|poll|award)s?\b",re.I)
REGION=re.compile(r'(?:\(|,\s*)([A-Z]{2}|UAE|EUS|Benelux|Middle East|LATAM)(?:\)|$)')
NOISE=re.compile(r'\s*\((?:timestamp|magazine excerpt|newspaper excerpt|fka ).*?\)',re.I)
# Spelling and regional-edition aliases only. No vote classifications here.
ALIASES={
    'aiasdiceawards':'diceawards','thediceawards':'diceawards','diceaward':'diceawards',
    'gdca':'gamedeveloperschoiceawards','gdcawards':'gamedeveloperschoiceawards','gdc':'gamedeveloperschoiceawards',
    'baftagamesawards':'bafta','baftaawards':'bafta','baftagameawards':'bafta',
    'tigavideogames':'tiga','tigagamesindustryawards':'tiga','tigaawards':'tiga',
    'goldenjoystick':'goldenjoystickawards','goldenjoysticks':'goldenjoystickawards',
    'thegoldenjoystickawards':'goldenjoystickawards',
    'actugamingnet':'actugaming','eurogamernet':'eurogamer','theguardian':'guardian',
    'pcgurumagazine':'pcguru','zingcz':'zing','backloggdcom':'backloggd',
    'nerdandoawards':'nerdando','nerdandoaward':'nerdando','vgtimesru':'vgtimes',
    'gamestargermany':'gamestar','tomshardwareitalygamedivision':'tomshardwareitaly','digitecgalaxus':'digitec',
    'wantnl':'want','ignblackbetaselectawards':'ignaustraliaselectawards',
    'premiosxatakanordvpn':'premiosxataka','premiosxatakaorange':'premiosxataka',
    'theavocado':'avocado','ruliwebcom':'ruliweb','tga':'thegameawards',
    'gryonlinepl':'gryonline','novastreamnetwork':'novastream','spaziogamesit':'spaziogames',
    'famitsudengeki':'famitsudengekigameawards','gamechoiceawards':'gamedeveloperschoiceawards',
    'famitsu超流行りケー大賞':'famitsu','ファミ通超流行りケー大賞':'famitsu',
    '週刊ファミ通超流行りケー大賞':'famitsu','gdcgamedeveloperschoiceawards':'gamedeveloperschoiceawards',
    'ファミ通電撃ケームアワート':'famitsudengekigameawards',
    'ignuk':'ign','ignus':'ign','wccftechcom':'wccftech',
}
def identity(a):
    name=unicodedata.normalize('NFKC',a['outlet'].replace('´',"'")).strip()
    match=REGION.search(name)
    country=fold(match[1] if match else a.get('country') or '')
    region=REGIONS.get(country,country.upper() or 'XX')
    s=NOISE.sub('',REGION.sub('',name))
    public=bool(a.get('playerChoice') or a.get('playerFlag') or READER.search(s))
    critics=bool(re.search(r'critic[s’\x27 ]*choice',s,re.I))
    s=re.sub(r'critic[s’\x27 ]*choice','',s,flags=re.I)
    raw=fold(re.sub(r'\b20[0-9]{2}\b','',READER.sub('',s)))
    issuer=ALIASES.get(raw,raw)
    if not issuer:issuer='label'+fold(name)
    if region=='XX' and issuer in ('famitsu','famitsudengekigameawards'):region='JP'
    if issuer=='goldenjoystickawards' and region=='XX':region='GB'
    if issuer=='wccftech' and region in ('CA','US','PK','AE'):region='INTL'
    if issuer=='goharu' and region=='XX':region='RU'
    if issuer=='ign' and region in ('MENA','BENELUX','JP'):
        issuer={'MENA':'ignmiddleeast','BENELUX':'ignbenelux','JP':'ignjapan'}[region]
    if issuer=='ignmiddleeast':region='MENA'
    if issuer=='eurogamer' and region=='DE':issuer='eurogamerde'
    kind='audience' if public else 'main'
    if critics:kind='critics'
    if issuer=='famitsu' and not public:kind='industry-survey'
    if issuer=='famitsudengekigameawards':kind='audience'
    if issuer=='famitsu' and re.search(r'超流行|industry|creator|survey',a.get('award',''),re.I):kind='industry-survey'
    if issuer=='gamekapocs' and 'szerintetek' in a.get('url','').lower():kind='audience'
    explicit=a.get('awardType') or a.get('ballotType')
    if explicit:
        val=fold(explicit)
        if READER.search(explicit):kind='audience'
        elif issuer=='famitsu' and re.search(r'超流行|industry|creator|survey',explicit,re.I):kind='industry-survey'
        else:kind={'reader':'audience','readers':'audience','player':'audience','players':'audience','public':'audience','community':'audience','industrysurvey':'industry-survey','editors':'editorial','developers':'industry','gameoftheyear':'main','goty':'main'}.get(val,val)
    return '/'.join([region,issuer,kind])

def catalog(root=ROOT):
    reg=json.loads((root/'global-rules.json').read_bytes())
    if reg.get('version')!=1:raise ValueError('Unsupported global rule registry')
    return reg

def key_for(a,year,uid,reg):
    if uid in reg.get('awaitingIdentity',{}):
        return None
    key=reg.get('bindings',{}).get(uid,identity(a))
    if not key:return None
    key=reg.get('aliases',{}).get(key,key)
    for period in reg.get('periods',{}).get(key,[]):
        if period.get('from',0)<=year<=period.get('through',9999):return period['rule']
    return key

def resolve(r,reg):
    key=r.get('ruleKey')
    if not key or r.get('status')=='verified':return
    entry=reg['rules'].get(key)
    if not entry:return
    if key in reg.get('limited',{}) and r.get('id') not in reg['limited'][key]:
        return
    r.update(status='inherited',inherited=entry['category'],sourceId=entry['sourceId'],
             sourceYear=entry['year'],sourceChecked=entry['checked'],evidence=entry['evidence'],
             quote=entry['quote'],basis=entry['basis'],voters=entry['voters'],method=entry['method'],
             summary=entry['summary'],confidence=entry['confidence'],weight=None,verified=None,checked=None,
             reason=None,links=entry.get('links',[]))

