from pathlib import Path
import html,sys,zipfile,json,collections,csv
from inventory import ROOT,DATA
from report import report
folder=Path(sys.argv[2])
rows,x,years,fields=report(Path(sys.argv[1]),folder)
n=len(rows)
esc=lambda s:html.escape(str(s),quote=True)
percent=lambda a:f'{100*a/n:.2f}%'
def table(head,lines):
    def tr(row,tag='td'):
        return '<tr>'+''.join('<'+tag+'>'+str(value)+'</'+tag+'>' for value in row)+'</tr>'
    return '<div class="wrap"><table><thead>'+tr(head,'th')+'</thead><tbody>'+''.join(tr(row) for row in lines)+'</tbody></table></div>'
def tags(k):
    return ' / '.join(map(str,k))
def stat(k,name):
    return f'<article><b>{x[k]:,}</b>{name}<small>{percent(x[k])} · 按获奖记录计</small></article>'
def link(u,title):return '<a rel="noreferrer" target="_blank" href="'+esc(u)+'">'+esc(title)+' ↗</a>' if u and u.startswith(('https://','http://')) else '—'
delta=x['transitions']
pending=[r for r in rows if r['status']=='pending']
def cause(r):
    if r.get('conflict'):return '来源与奖项冲突'
    if not r.get('ruleKey'):return '同名分项无法区分'
    if not r.get('tries'):return '同一机制已有调查记录，未再访问本行'
    if r.get('investigated'):return '专项调查后证据仍不足'
    if r['reason'].startswith('仅找到年度'):return '仅能追溯到年度汇总'
    if r.get('bodyScanned'):
        if '音视频' in r['reason']:return '音视频页面缺少可核对文字'
        if len(r.get('signals',[]))>1:return '多类信号共存，需要区分分项与票权'
        if not r.get('matched'):return '游戏名与年份未同时匹配，需检查译名与跳转'
        if r.get('signals'):return '发现评选线索，仍需核定该届分项与参与者'
        return '初查未定位决定权，需进一步查阅'
    return '原始访问 · '+r['reason'].split('；')[0]
breakdown=collections.Counter(cause(r) for r in pending)
games=x['games']
order=(0,1,2,3,4,13,5,6)
def year_line(r):
    return [r[i] for i in order]+[tags(r[7:10]),tags(r[10:13])]
combined=['合计']+[sum(r[i] for r in years) for i in range(1,14)]
years_table=table(['年份','奖项总数','获奖记录','游戏数','直接核实','规则继承','待核实','改类','原 媒体 / 玩家 / 开发者','现 媒体 / 玩家 / 开发者'],[year_line(r) for r in years+[combined]])
changes=table(['年度','机构与获奖作品','调整','投票人员与方式','原始证据'],([r['year'],esc(r['outlet'])+'<br><small>'+esc(r['game'])+'</small>',esc(r['change']),esc(r['voters'])+'<br>'+esc(r['method']),link(r['evidence'],'原文')+'<br><small>'+esc(r.get('checked') or str(r.get('sourceYear'))+' 年依据 · 规则继承')+'</small>'] for r in rows if r['change']))
status=json.loads((DATA/'index.json').read_bytes())['status']['era-2026']
page=f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>次元裂痕 · 2014–2026 评选规则审计</title>
<style>*{{box-sizing:border-box}}body{{margin:auto;max-width:1220px;padding:4vw 20px;color:#e7ecf6;background:#0b0e13;font:16px/1.8 system-ui,'Microsoft YaHei',sans-serif}}h1{{font-size:clamp(24px,4vw,40px);line-height:1.25}}h2{{margin:1.6em 0 .5em}}small,p{{color:#b3bfd0}}a,strong,header,b{{color:#f6c463}}header{{letter-spacing:.14em}}main{{display:grid;gap:10px;grid-template-columns:repeat(auto-fit,minmax(210px,1fr))}}article,.wrap{{border:1px solid #2c3648;background:#121821;border-radius:9px}}article{{padding:18px}}article b,article small{{display:block}}article b{{font-size:30px}}.wrap{{overflow:auto}}table{{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}}th,td{{padding:10px;white-space:nowrap;text-align:left;border-bottom:1px solid #273040}}th{{background:#202938}}tr:hover{{background:#1e2634}}section td:nth-child(4),section td:nth-child(2){{white-space:normal;min-width:195px;overflow-wrap:anywhere}}footer{{font-size:13px;color:#9cabbc;overflow-wrap:anywhere;margin:28px 0}}@media print{{body,article,.wrap,th,td{{background:white;color:black}}*{{color:black!important}}table{{font-size:9px}}.wrap{{overflow:visible}}td,th{{padding:3px;white-space:normal}}tr{{break-inside:avoid}}}}</style>
<header>次元裂痕 GOTY TRACKER　/　{esc(status['success'][:10])}</header>
<h1>2014–2026 年度游戏评选规则审计</h1>
<p>本次审计覆盖 {combined[1]:,} 项年度奖、{n:,} 条获奖记录和 {games} 条游戏年度记录。并列奖按获奖作品分别计入。统计以同步于 {esc(status['success'])} 的数据库为准。</p>
<main>{stat('attempted','有单条访问尝试')}{stat('verified','直接核实')}{stat('inherited','规则继承')}{stat('pending','待核实')}</main>
<h2>全局规则与证据</h2>
<p>按地区和媒体标识归并，原始标签 {x['outletLabels']:,} 个，可识别 {x['editions']:,} 个机构或地区版本，其中 {x['attemptedEditions']:,} 个有访问尝试。名称归一无法保证对应独立法人。{x['registeredOutlets']} 个机构或地区版本已收录 <strong>{x['registered']} 种机制</strong>，合计覆盖 {x['covered']:,} 条记录（{percent(x['covered'])}）。其中直接核实仅计有本条原文及评选机制证据的记录。</p>
<p>累计有 {x['readable']:,} 条初查可扫描正文，{x['searched']:,} 条有补充检索，{x['investigated']:,} 条有专项调查记录。各项存在重叠。访问受限、超时或搜索命中不计为核实。没有重新逐年查询。同一地区、机构及分项优先复用已存证据，保留已有直接核实记录。继承项展示样本年份和证据，不填本届核实日期或权重字段，人员与计分说明来自样本。</p>
<p>受邀开发者、制作人、行业相关人士及知名人士的个人排名汇总按开发者选择处理。媒体编辑、公众和行业分项分开。BAFTA 最佳游戏依据已知制度变动区分 2022 及以前赛季与 2023 起的赛季。缺乏决定权证据的混合评选不自动改类。</p>
<h2>各年复核结果</h2>{years_table}
<p>与本次上线前的备份相比，调整 {x['changed']} 条，其中媒体转开发者 {delta.get('媒体 → 开发者',0)}，玩家转开发者 {delta.get('玩家 → 开发者',0)}，其他 {x['changed']-delta.get('媒体 → 开发者',0)-delta.get('玩家 → 开发者',0)}。逐游戏核对年度总数、游戏获奖数、综合获奖率、年度和历史排名，以及三类之和。均一致。原始年度文件和变更日志逐字节一致。原库联投及并列记录原样保留。</p>
<p>按现存记录与首轮审计前分类对照，累计调整 {x['cumulative']} 条。{'，'.join(esc(k)+' '+str(v) for k,v in x['cumulativeTransitions'].items())}。首轮后自动同步新增记录以首次收录分类作基准，累计对照不包含已从源中移除的旧行。</p>
<section><h2>本次调整证据</h2>{changes}</section>
<h2>待核实原因</h2>
<p>{x['unresolvedKeys']:,} 种未确认机制，另有 {x['ambiguous']} 条尚不能唯一对应分项。保留原分类。以下按主要原因归组，逐条情况见 pending.csv。</p>
{table(['主要原因','记录数'],[(esc(k),v) for k,v in breakdown.most_common()])}
<h2>随附核查表</h2>
<p>awards.csv 为全量记录，mechanisms.csv 为全局规则索引，inherited.csv 列出继承关系，changes.csv 和 cumulative.csv 分别为本次和累计变化，years.csv 为年度对照。规则原文、证据链接和依据日期在表内。所有文件为同一版本。</p>
<footer>审计前版本 {esc(x['baseline'])} · 仅处理新增机构和评选类型，已调查未明确的规则不会循环重查。</footer></html>"""
(folder/'GOTY-Audit.html').write_text(page,encoding='utf8')
for f,qty in [('awards',n),('pending',x['pending']),('changes',x['changed']),('years',len(years)),('inherited',x['inherited']),('mechanisms',x['registered']),('cumulative',x['cumulative'])]:
    with (folder/(f+'.csv')).open(encoding='utf-8-sig',newline='') as fp:
        assert sum(1 for r in csv.DictReader(fp))==qty
with zipfile.ZipFile(folder/'GOTY-Audit.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
    for f in ['GOTY-Audit.html','awards.csv','pending.csv','changes.csv','inherited.csv','cumulative.csv','mechanisms.csv','years.csv','summary.json']:z.write(folder/f,f)
    z.write(ROOT/'rules.json','rules.json')
    z.write(ROOT/'global-rules.json','global-rules.json')
with zipfile.ZipFile(folder/'GOTY-Audit.zip') as z:assert not z.testzip()
print('archive OK')
