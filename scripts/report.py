"""Validate immutable aggregates against a pre-audit repository ZIP and export UTF-8 tables."""
import csv,json,re,zipfile,sys,collections,html,unicodedata
from pathlib import Path
from inventory import DATA,inventory
from urllib.parse import urlsplit
NAMES={'media':'媒体','player':'玩家','developer':'开发者'}
COLS={'id':'记录编号','year':'年度','outlet':'原始媒体或机构标签','country':'国家或地区','award':'奖项名称或原始标签','game':'获奖游戏',
      'original':'最早分类','prior':'审计前分类','verified':'核实后分类','category':'当前统计分类','change':'本次变化',
      'status':'核实状态','voters':'参与者','method':'投票或计分办法','weight':'票权或分值','summary':'中文规则摘要',
      'basis':'分类理由','url':'原始记录链接','evidence':'证据原文地址','quote':'关键证据摘录','links':'补充核查链接',
      'confidence':'证据可信度','checked':'核实日期','reason':'待核实原因','investigated':'专项调查记录','searched':'批次补充搜索',
      'pagesOpened':'首批请求打开的网页数','searchPages':'首批候选网址','altURLs':'同站补查候选','altStates':'同站补查状态','altRead':'同站可读页数','altMatch':'同站候选出现年份和游戏名',
      'query':'批次检索词','candidate':'汇总页还原的候选链接','titleMatch':'汇总行游戏字符串匹配',
      'attempted':'首次审计批次最近抓取时间 UTC','sourceState':'初查访问状态','tries':'初查尝试数','bodyScanned':'有可扫描页面文本',
      'matched':'文本游戏名与年份同时匹配','signals':'文本线索（非判定）','conflict':'已标记冲突','archive':'存档候选','archiveState':'存档访问状态',
      'digest':'初查正文摘要值','scope':'年度来源组','gameId':'游戏编号','index':'原始位置（从0起）'}
COLS.update(ruleKey='全局规则编号',inherited='继承分类',sourceYear='样本年份',sourceId='规则依据记录编号',sourceChecked='依据核实日期',supplementalState='补查响应状态')
COLS.update(initialAudit='首轮审计前分类',cumulative='相对首轮审计前变化')
def val(k,x):
    if k in ('original','prior','verified','category','inherited','initialAudit'):return NAMES.get(x,'')
    if k=='confidence':return {'high':'高','medium':'中'}.get(x,'')
    if k=='status':return {'verified':'直接核实','pending':'待核实','inherited':'规则继承'}[x]
    if x is None:return ''
    if isinstance(x,bool):return '是' if x else '否'
    if isinstance(x,list):x=' | '.join(x)
    if isinstance(x,str) and re.match(r'^\s*[=+@-]',x):return "'"+x
    return x
def report(base,folder):
    folder.mkdir(parents=True,exist_ok=True)
    z=zipfile.ZipFile(base)
    prefix=z.namelist()[0].split('/')[0]+'/site/data/'
    prior=json.loads(z.read(prefix+'index.json'))
    now=json.loads((DATA/'index.json').read_bytes())
    assert now['status']==prior['status'] and now['attempt']==prior['attempt']
    rows=sorted(inventory().values(),key=lambda r:(r['year'],r['gameId'],r['index']))
    summaries=[]
    checks=0
    group=lambda s:s['year']
    for a,b in zip(sorted(prior['seasons'],key=group),sorted(now['seasons'],key=group),strict=True):
        year=a['year']
        code=f"{a['scope']}-{year}"
        assert a['total']==b['total'] and year==b['year']
        rel='seasons/'+code+'.json'
        assert z.read(prefix+rel)==(DATA/rel).read_bytes(),rel
        before=json.loads(z.read(prefix+'rules-'+code+'.json'))
        new=json.loads((DATA/('rules-'+code+'.json')).read_bytes())
        stats=[]
        for g,h in zip(a['games'],b['games'],strict=True):
            checks+=1
            assert all(g[k]==h[k] for k in ['id','title','season','scope','wins','rate','total','rank','historic','historicRate']),(year,g['id'])
            oldrows=before[g['id']]
            nr=new[g['id']]
            for x,y in zip(oldrows,nr,strict=True):
                assert x['category']==y.get('prior',y['original'])
                assert x['url']==y['url'] and x['outlet']==y['outlet']
                if y['status']=='pending':assert y['category']==x['category']
                if y['status']=='inherited':
                    assert not y['verified'] and not y.get('checked') and y.get('inherited')==y['category']
            for cat in NAMES:
                assert sum(x['category']==cat for x in oldrows)==g[cat+'Wins']
                assert sum(x['category']==cat for x in nr)==h[cat+'Wins']
            assert sum(h[c+'Wins'] for c in NAMES)==h['wins']
        rr=[r for r in rows if r['year']==year]
        summaries.append([year,a['total'],len(rr),len(b['games']),sum(bool(r['verified']) for r in rr),
            sum(r['status']=='pending' for r in rr),sum(r['prior']!=r['category'] for r in rr),
            *[sum(r[k]==c for r in rr) for k in ('prior','category') for c in NAMES],sum(r['status']=='inherited' for r in rr)])
    assert z.read(prefix+'changes.json')==(DATA/'changes.json').read_bytes()
    for r in rows:
        r.setdefault('prior',r['original'])
        r.setdefault('initialAudit',r['prior'])
        r['cumulative']='' if r['initialAudit']==r['category'] else NAMES[r['initialAudit']]+' → '+NAMES[r['category']]
        r['change']='' if r['prior']==r['category'] else NAMES[r['prior']]+' → '+NAMES[r['category']]
        if r['status']!='pending':assert r.get('evidence') and r.get('quote')
        else:assert r['reason']
    def csvfile(name,head,lines):
        with (folder/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f)
            w.writerow(head)
            w.writerows(lines)
    edits=[r for r in rows if r['change']]
    pending=[r for r in rows if r['status']=='pending']
    inherited=[r for r in rows if r['status']=='inherited']
    cumulative=[r for r in rows if r['cumulative']]
    for name,rs in [('awards',rows),('changes',edits),('pending',pending),('inherited',inherited),('cumulative',cumulative)]:
        csvfile(name,COLS.values(),([val(k,r.get(k)) for k in COLS] for r in rs))
    from mechanisms import catalog
    db=catalog()
    samples={r['id']:r for r in rows}
    fields=('ruleKey','outlet','country','award','category','year','voters','method','weight','summary','basis','evidence','quote','checked','confidence','id')
    counts=collections.Counter((r['ruleKey'],r['status']) for r in rows)
    csvfile('mechanisms',[COLS[k] for k in fields]+['直接核实数','规则继承数'],(
        [val(f,samples[entry['sourceId']].get(f)) for f in fields]+[counts[k,'verified'],counts[k,'inherited']]
        for k,entry in sorted(db['rules'].items())))
    columns=['年份','年度奖项总数','获奖记录','游戏数','已核实','待核实','改类','原媒体','原玩家','原开发者','现媒体','现玩家','现开发者']
    columns[4]='直接核实'
    columns.append('规则继承')
    csvfile('years',columns,summaries)
    def media(r):
        s=unicodedata.normalize('NFKC',r['outlet']).strip()
        s=re.sub(r"(?i)\s*(?:\((?:[A-Za-z]{2,3}|(?:readers?|players?|users?|community|public|fans?|audience|people)[’'´]?s? (?:choice|vote|award)s?)\)|(?:readers?|players?|users?|community|public|fans?|audience|people)[’'´]?s? choice)\s*$",'',s)
        return re.sub(r'\s*\([A-Z]{2,3}\)$','',s).strip().casefold()
    summary=dict(total=len(rows),games=checks,outletLabels=len({r['outlet'] for r in rows}),normalizedLabels=len({media(r) for r in rows}),
        attempted=sum(bool(r.get('tries')) for r in rows),readable=sum(bool(r.get('bodyScanned')) for r in rows),matched=sum(bool(r.get('matched')) for r in rows),
        editions=len({r['ruleKey'].rsplit('/',1)[0] for r in rows if r.get('ruleKey')}),
        attemptedEditions=len({r['ruleKey'].rsplit('/',1)[0] for r in rows if r.get('ruleKey') and r.get('tries')}),
        ambiguous=sum(not r['ruleKey'] for r in pending),
        cumulative=len(cumulative),cumulativeTransitions=dict(collections.Counter(r['cumulative'] for r in cumulative)),
        archive=sum(bool(r.get('archiveState')) for r in rows),archiveOK=sum(r.get('archiveState')=='200' for r in rows),
        searched=sum(bool(r.get('searched')) for r in rows),investigated=sum(bool(r.get('investigated')) for r in rows),
        investigatedLabels=len({r['outlet'] for r in rows if r.get('investigated')}),
        firstBatchPages=sum(r.get('pagesOpened',0) for r in rows),additional=sum(bool(r.get('altURLs')) for r in rows),
        additionalReadable=sum(bool(r.get('altRead')) for r in rows),additionalMatches=sum(bool(r.get('altMatch')) for r in rows),
        verifiedLabels=len({r['outlet'] for r in rows if r.get('verified')}),
        priorVerified=sum(bool(r.get('verified')) for season in prior['seasons'] for items in json.loads(z.read(prefix+'rules-'+season['scope']+'-'+str(season['year'])+'.json')).values() for r in items),
        verified=sum(r['status']=='verified' for r in rows),inherited=len(inherited),covered=len(rows)-len(pending),
        registered=len({r.get('ruleKey') for r in rows if r['status']!='pending'}),
        registeredOutlets=len({r['ruleKey'].rsplit('/',1)[0] for r in rows if r['status']!='pending'}),
        unresolvedKeys=len({r.get('ruleKey') for r in pending if r.get('ruleKey')}),
        supplementalReadable=sum(r.get('supplementalState')=='text' for r in rows),
        changed=len(edits),pending=len(pending),conflicts=sum(bool(r.get('conflict')) for r in rows),
        transitions=dict(collections.Counter(r['change'] for r in edits)),reasons=dict(collections.Counter(r['reason'] for r in pending)),baseline=z.comment.decode())
    (folder/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
    print({k:v for k,v in summary.items() if k!='reasons'})
    print(*summaries,sep='\n')
    return rows,summary,summaries,columns
if __name__=='__main__':
    report(Path(sys.argv[1]),Path(sys.argv[2]))
