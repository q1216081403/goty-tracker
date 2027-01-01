'use strict';
const words = {
 audit:['全站分类进度','全站分類進度','Classification progress'],
 classified:['已分类','已分類','Classified'],
 awaiting:['待确认','待確認','Unclassified'],
 direct:['直接核实','直接核實','Direct evidence'],
 provisional:['暂定','暫定','Provisional'],
 historyLabel:['历史分类','歷史分類','Historical label'],
 preliminary:['初步判断','初步判斷','Preliminary'],
 typeRate:['分类获奖率','分類獲獎率','Category share'],
 updatedRules:['分类更新','分類更新','Rules updated'],
 allTypes:['全部奖项','全部獎項','All awards'],
 auditNote:['分项含历史分类与初步判断，仍在核实，后续调整不影响年度总数。','分項含歷史分類與初步判斷，仍在核實，後續調整不影響年度總數。','Counts include historical and preliminary labels under review. Annual totals stay the same.'],
 awardSplit:['奖项构成','獎項構成','Award breakdown'],
 developerChoice:['开发者选择','開發者選擇','Developers’ choice'],
 brand:['次元裂痕','次元裂痕','Rift'],year:['年度榜','年度榜','Seasons'],history:['历史榜','歷史榜','All time'],champions:['历年冠军','歷年冠軍','Champions'],
 studio:['开发商','開發商','Developers'],publisher:['发行商','發行商','Publishers'],compare:['游戏对比','遊戲比較','Compare'],
 sources:['奖项来源','獎項來源','Sources'],count:['获奖数','獲獎數','Wins'],rate:['获奖率','獲獎率','Share'],media:['媒体选择','媒體選擇','Media choice'],player:['玩家选择','玩家選擇','Player choice'],rank:['排名','排名','Rank'],
 game:['游戏','遊戲','Game'],total:['奖项总数','獎項總數','Tracked awards'],games:['获奖游戏','獲獎遊戲','Winning games'],
 search:['搜索游戏','搜尋遊戲','Search games'],outlet:['搜索媒体或机构','搜尋媒體或機構','Search outlets'],
 share:['分享榜单','分享榜單','Share ranking'],leader:['年度领跑','年度領跑','Season leader'],archive:['已归档','已封存','Archived'],
 sync:['同步成功','同步成功','Synced'],failure:['同步异常 · 保留上一版','同步異常 · 保留上一版','Sync issue · saved data shown'],
 pending:['等待数据','等待資料','Awaiting data'],stale:['同步延迟','同步延遲','Sync delayed'],
 updated:['最后成功同步','最後成功同步','Last successful sync'],empty:['没有匹配记录','沒有相符紀錄','No matching records'],
 origin:['统计来源','統計來源','Dataset'],release:['发售年份','發售年份','Release year'],
 chart:['历年冠军趋势','歷年冠軍趨勢','Season leader trends'],
 gameTrend:['赛季获奖趋势','賽季獲獎趨勢','Season award trend'],
 timeline:['最近同步动态','最近同步活動','Recent changes'],
 initial:['首次收录','首次收錄','Initial import'],added:['新增奖项记录','新增獎項紀錄','New award records'],
 historyList:['历史榜单','歷史榜單','All-time rankings'],
 historical:['历史名次','歷史名次','All-time rank'],published:['年度榜单','年度榜單','Season rankings'],
 back:['返回年度榜','返回年度榜','Back to season'],link:['原始链接','原始連結','Original link'],
 unknown:['来源链接缺失','來源連結缺失','Source link unavailable'],error:['数据暂时无法加载，请刷新重试。','資料暫時無法載入，請重新整理。','Data could not load. Refresh to try again.'],
 pick:['加入对比','加入比較','Add to compare'],remove:['移出对比','移出比較','Remove from compare'],
 select:['在排行榜中点 ＋ 添加游戏，最多四款。','在排行榜中點 ＋ 加入遊戲，最多四款。','Use + on a ranking to compare up to four games.'],
 credit:['联名公司各计全额，缺失公司信息的游戏未计入。','聯名公司各計全額，缺失公司資訊的遊戲未計入。','Each credited company receives full wins. Entries with missing credits are omitted.'],
 image:['下载榜单图片','下載榜單圖片','Download ranking image'],topTen:['前十条','前十筆','First ten entries'],
 incomplete:['跟踪范围有限','追蹤範圍有限','Limited tracking coverage'],
 fallback:['本年度档案尚未收录奖项。','本年度檔案尚未收錄獎項。','This season has no imported awards yet.']
};
const el = id => document.getElementById(id);
const html = value => String(value == null ? '' : value).replace(/[&<>"']/g, c =>
 ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const url = value => /^https?:\/\//i.test(value || '') ? html(value) : '';
const stored = (name, fallback) => { try { return JSON.parse(localStorage.getItem(name)) ?? fallback; } catch (_) { return fallback; } };
const save = (name, value) => { try { localStorage.setItem(name, JSON.stringify(value)); } catch (_) {} };
// Start the refreshed site in Simplified Chinese for all visitors.  Keep a
// versioned preference key so an older English selection cannot override the
// new default after the deployment.
let lang = Math.max(0, Math.min(2, Number(stored('language-v2', 0)) || 0));
let picks = stored('picks', []);
let db, route, displayed = [], token = 0;
const details = {};
const t = key => words[key][lang];
const ballotLabel = key => t(key==='developer'?'developerChoice':key==='pending'?'awaiting':key);
const ballotTypes = ['media','player','developer','pending'];
function auditNote() {
 const a=db.audit;
 if(!a)return '';
 const fmt=n=>n.toLocaleString('en-US');
 return '<aside class="audit-note" data-audit="'+html(a.version)+'"><div><strong>'+t('audit')+' · '+percent(a.classificationPercent)+'</strong><span>'+
  t('classified')+' '+fmt(a.classified)+' / '+fmt(a.total)+'</span><span>'+t('direct')+' '+fmt(a.direct)+'</span><span>'+
  t('provisional')+' '+fmt(a.historical+a.preliminary)+'</span><span>'+t('awaiting')+' '+fmt(a.pending)+'</span><time datetime="'+html(a.updated)+'">'+
  t('updatedRules')+' · '+html(time(a.updated))+'</time></div><p>'+t('auditNote')+'</p></aside>';
}
function ballotPicker(){
 return '<select id="ballot" aria-label="'+t('awardSplit')+'"><option value="">'+t('allTypes')+'</option>'+
  ballotTypes.map(k=>'<option value="'+k+'">'+ballotLabel(k)+'</option>').join('')+'</select>';
}
function matchesBallot(a){
 const filter=el('ballot').value;
 return !filter || (a.rule && (a.rule.category || 'pending')===filter);
}
const name = g => (lang === 0 && g.zh) || (lang === 1 && g.tw) || g.title;
const percent = n => n==null?'—':Number(n).toFixed(2) + '%';
const time = value => value ? new Date(value).toLocaleString(document.documentElement.lang) : '—';
const all = () => db.seasons.flatMap(s => s.games);
const gameKey = g => [g.scope, g.season, g.id].join('/');
const routeLink = (page, ...values) => '#' + [page, ...values].map(encodeURIComponent).join('/');
const gameLink = g => routeLink('game',g.scope,g.season,g.id);
const awardName = g => g ? html(name(g)) : '—';
const scopeTools = (page, chosen) => '<div class="tabs">' + ((page === 'studio' || page === 'publisher') ? ['all'] : ['meta','era']).map(id => {
 const years = db.seasons.filter(s => id === 'all' || s.scope === id).map(s => s.year);
 if (!years.length) return '';
 const first = Math.min(...years);
 const last = Math.max(...years);
 return '<a class="' + ((id === chosen || (id === 'all' && !chosen)) ? 'active' : '') + '" href="' + routeLink(page,id) + '">' +
  first + (first === last ? '' : '–' + last) + '</a>';
}).join('') + '</div>';
const heading = label => '<h1 class="page-title">' + t(label) + '</h1>';
const meter = rate => '<div class="meter" aria-hidden="true"><i style="width:' + Math.max(0,Math.min(100,rate)) + '%"></i></div>';
const coverInitials = g => Array.from(name(g).trim()).slice(0, 2).join('').toUpperCase();
const placeholder = initials => '<span class="thumb cover-fallback" aria-hidden="true">' + html(initials) + '</span>';
const image = (g, klass) => {
 const thumbnail = klass === 'thumb';
 if (!url(g.cover)) return thumbnail ? placeholder(coverInitials(g)) : '';
 return '<img class="' + klass + '" ' + (thumbnail ? 'loading="lazy"' : 'fetchpriority="high"') +
  ' data-initials="' + html(coverInitials(g)) + '" decoding="async" alt="" src="' + url(g.cover) + '">';
};
const stat = (label, value) => '<span><b>' + value + '</b>' + t(label) + '</span>';
const choiceCounts = g => {
 return {player: g.playerWins ?? '—', media: g.mediaWins ?? '—'};
};
const metricSet = g => '<div class="metrics">' + stat('count',g.wins) + stat('rate',percent(g.rate)) +
 ballotTypes.map(k=>'<span data-category="'+k+'"><b>'+g[k+'Wins']+'</b>'+ballotLabel(k)+
 (k==='pending'?'':'<small>'+percent(g[k+'Share'])+'</small>')+'</span>').join('')+stat('total',g.total)+'</div>';
function categoryNote(totals,history=false) {
 const scope=history?['历年','歷年','all seasons'][lang]:['当年','當年','this season'][lang];
 const formula=['分类获奖率 = 游戏该类获奖数 ÷ '+scope+'同类获奖记录总数。并列各计一条。',
  '分類獲獎率 = 遊戲該類獲獎數 ÷ '+scope+'同類獲獎紀錄總數。並列各計一條。',
  'Category share = game wins in that category ÷ all wins in that category for '+scope+'. Each tied winner counts separately.'][lang];
 const industry=['开发者选择含 Fami通式受邀业界人士综合评选。','開發者選擇含 Fami通式受邀業界人士綜合評選。','Developer choice includes Famitsu-style votes by invited industry figures.'][lang];
 return '<strong class="category-totals">'+ballotTypes.map(k=>ballotLabel(k)+' '+totals[k]).join(' · ')+'</strong><br>'+formula+' '+industry;
}
const seasonFor = (year, scope) => db.seasons.find(s => s.year === year && s.scope === scope);
const preferred = year => seasonFor(year,'era') || seasonFor(year,'meta');
const fetchData = path => fetch('data/' + path, {cache:'no-cache'}).then(r => {
 if (!r.ok) throw new Error('HTTP ' + r.status);
 return r.json();
});
function loadSeason(s) {
 const k = s.scope + '-' + s.year;
 if (!details[k]) details[k] = Promise.all([fetchData('seasons/' + k + '.json'),fetchData('rules-'+k+'.json')]).then(([s,r])=>{
  for(const g of s.games) g.awards.forEach((a,i)=>{
   const rule=r[g.id]?.[i];
   if(!rule || rule.url!==a.url || rule.outlet!==a.outlet) throw new Error('Season version mismatch');
   a.rule=rule;
  });
  return s;
 }).catch(error => { delete details[k]; throw error; });
 return details[k];
}
function status(s, year = s && s.year) {
 const update = db.status['era-' + year];
 const active = year === db.current && (!s || s.scope === 'era');
 const state = active ? update : (s && db.status[s.scope + '-' + s.year]);
 let label = t('archive');
 if (state && state.state === 'failed') label = t('failure');
 else if (active && (!state || !s)) label = t('pending');
 else if (active) label = Date.now() - Date.parse(db.attempt) > 5400000 ? t('stale') : t('sync');
 return '<div class="status"><strong class="' + (label === t('sync') ? '' : 'warn') + '">● ' + label +
 '</strong><span>' + t('updated') + ' · ' + html(time((state && state.success) || (s && s.updated))) + '</span></div>';
}
function hero(g, detail = false) {
 const heading = detail ? awardName(g) : '<a href="' + gameLink(g) + '">' + awardName(g) + '</a>';
 return '<article class="hero">' + image(g,'hero-cover') + '<div class="hero-inner"><div class="eyebrow">🏆 ' + t(detail ? 'game' : 'leader') +
 ' / ' + g.season + '</div><h2>' + heading + '</h2>' +
 (name(g) !== g.title ? '<div class="sub">' + html(g.title) + '</div>' : '') + metricSet(g) + '</div></article>';
}
function match(g, query) {
 return [g.title,g.zh,g.tw,g.season].some(v => String(v || '').toLowerCase().includes(query));
}
function list(games, mode = 'year') {
 const rateRank = mode === 'rate';
 const field = mode === 'year' ? 'rank' : rateRank ? 'historicRate' : 'historic';
 return '<div class="section-head"><h2>' + t(mode === 'year' ? 'published' : 'historyList') + ' <span class="muted">/ ' + games.length +
 '</span></h2><div class="tools"><input type="search" id="search" placeholder="' + t('search') + '" aria-label="' + t('search') +
 '"><select id="sort" aria-label="' + t('rank') + '"><option value="rank">' + t('rank') + '</option><option value="count">' +
 t('count') + '</option><option value="rate">' + t('rate') + '</option><option value="name">A–Z</option></select><button id="share">' +
 t('share') + '</button></div></div><div id="listing" class="panel" data-field="' + field + '"></div><div id="sharebox"></div>';
}
function wireList(games) {
 const listing = el('listing');
 const field = listing.dataset.field;
 for(const k of ballotTypes) el('sort').add(new Option(ballotLabel(k),k));
 listing.insertAdjacentHTML('beforebegin',auditNote());
 const note=document.createElement('p');
 note.className='muted';
 note.classList.add('audit-method');
 const history=field!=='rank';
 const totals=Object.fromEntries(ballotTypes.map(k=>[k,games.reduce((sum,g)=>sum+g[k+'Wins'],0)]));
 // Preserve annual rows for details, comparison and the overall standings.
 if(history)games=games.map(g=>{
  const copy={...g};
  for(const k of ballotTypes)copy[k+'Share']=totals[k]?Number((100*g[k+'Wins']/totals[k]).toFixed(4)):null;
  return copy;
 });
 note.innerHTML=categoryNote(totals,history);
 listing.before(note);
 const draw = () => {
  const query = el('search').value.trim().toLowerCase();
  const order = el('sort').value;
  const metric = {rank:(a,b) => a[field]-b[field],count:(a,b) => b.wins-a.wins,rate:(a,b) => b.wins*a.total-a.wins*b.total,name:(a,b) => name(a).localeCompare(name(b))}[order];
  const key=order+'Wins';
  const ordered = games.filter(g => metric || g[key]>0).sort((a,b) => (metric?metric(a,b):b[key]-a[key]) || a.title.localeCompare(b.title));
  let place=0;
  const places=new Map(ordered.map((g,i)=>{
   if(!i || ordered[i-1][key]!==g[key]) place=i+1;
   return [g,metric?g[field]:place];
  }));
  displayed = ordered.filter(g=>match(g,query));
  el('share').onclick = () => share(places,metric ? null : order,history);
  el('sharebox').replaceChildren();
  const type=metric ? t('count') : ballotLabel(order);
  listing.innerHTML = '<div class="row head"><span>#</span><span>' + t('game') + '</span><span>' + type +
   '</span><span>' + (metric?t('rate'):t('typeRate')) + '</span><span>' + t('awardSplit') + '</span><span></span></div>' + (displayed.length ? displayed.map(g => {
    const chosen = picks.includes(gameKey(g));
    const counts = choiceCounts(g);
    const split = [
     ['media', counts.media],
     ['player', counts.player],
     ['developerChoice', g.developerWins ?? '—'],
     ['awaiting', g.pendingWins ?? '—']
    ].map(([label, value]) => '<span><span>' + t(label) + '</span><b>' + value + '</b></span>').join('');
    return '<div class="row"><span class="num rank ' + (places.get(g) <= 3 ? 'podium' : '') + '">' + places.get(g) +
    '</span><a class="game" href="' + gameLink(g) + '">' + image(g,'thumb') + '<div><b>' + awardName(g) +
    '</b><small>' + html(name(g) !== g.title ? g.title : (g.developers || []).join(' · ')) +
    (field !== 'rank' ? ' · ' + g.season : '') + '</small></div></a><span class="num">' + (metric?g.wins:g[key]) +
    '</span><span class="rate">' + percent(metric?g.rate:g[order+'Share']) + meter(metric?g.rate:g[order+'Share']) + '</span><span class="choices">' + split + '</span><button class="pick" aria-pressed="' +
    chosen + '" data-pick="' + html(gameKey(g)) + '" aria-label="' + t(chosen ? 'remove' : 'pick') + '">' +
    (chosen ? '✓' : '+') + '</button></div>';
   }).join('') : '<p class="empty">' + t('empty') + '</p>');
 };
 el('search').oninput = draw;
 el('sort').onchange = draw;
 listing.onclick = event => {
  const id = event.target.dataset.pick;
  if (!id) return;
  picks = picks.includes(id) ? picks.filter(p => p !== id) : picks.concat(id).slice(-4);
  save('picks',picks);
  draw();
  listing.querySelector('[data-pick="' + id + '"]').focus();
 };
 draw();
}
function share(places,kind,history) {
 const rows = displayed.slice(0,10);
 if (!rows.length) return;
 const canvas = document.createElement('canvas');
 canvas.width = 920;
 canvas.height = 148 + rows.length * 52;
 const ctx = canvas.getContext('2d');
 ctx.fillStyle = '#101318';
 ctx.fillRect(0,0,canvas.width,canvas.height);
 ctx.fillStyle = '#efc776';
 ctx.font = 'bold 31px sans-serif';
 ctx.fillText('✦ ' + t('brand') + ' GOTY Tracker',35,50);
 ctx.font = '16px sans-serif';
 ctx.fillText((history ? t('history') : rows[0].season) + ' / ' + (kind ? ballotLabel(kind)+' · ' : '') + t('topTen'),35,83);
 rows.forEach((g,index) => {
  const y = 127 + index * 52;
  ctx.fillStyle = '#262a32';
  ctx.fillRect(34,y+13,852,1);
  ctx.font = 'bold 19px sans-serif';
  ctx.fillStyle = '#f2f3f5';
  ctx.fillText(places.get(g) + '  ' + name(g),35,y,620);
  ctx.textAlign = 'right';
  ctx.fillText((kind?g[kind+'Wins']:g.wins) + '     ' + percent(kind?g[kind+'Share']:g.rate),880,y);
  ctx.textAlign = 'left';
 });
 canvas.toBlob(blob => {
  if (!blob || !el('sharebox')) return;
  const box = el('sharebox');
  const link = URL.createObjectURL(blob);
  const previous = box.querySelector('a');
  if (previous) URL.revokeObjectURL(previous.href);
  box.innerHTML = '<div class="share"><a href="' + link + '" download="goty-ranking.png">' + t('image') + '</a></div>';
  if (typeof File !== 'function' || !navigator.canShare || !navigator.share) return;
  const file = new File([blob],'goty-ranking.png',{type:'image/png'});
  if (navigator.canShare({files:[file]})) navigator.share({files:[file],title:'GOTY Tracker'}).catch(() => {});
 },'image/png');
}
const latestYear=()=>Math.max(...db.seasons.filter(s=>s.games.length).map(s=>s.year));
function showYear(year) {
 const season = preferred(year);
 const tabs = Array.from({length: Math.max(1, db.current - 2013)}, (_,i) => db.current-i).map(y =>
  '<a href="' + routeLink('year',y) + '" class="' + (year === y ? 'active' : '') + '">' + y + '</a>').join('');
 el('main').innerHTML = '<div class="season-bar"><h1>' + year + ' / ' + t('year') + '</h1>' + status(season,year) + '</div>' +
  '<nav class="years" aria-label="' + t('year') + '">' + tabs + '</nav>' +
  (season ? hero(season.games[0]) + list(season.games)
  : '<p class="panel empty">' + t('fallback') + '</p>');
 if (season) {
  wireList(season.games);
  showChanges(season);
 }
}
function historicalRankings(mode) {
 const games = all();
 const years = db.seasons.map(s => s.year);
 el('main').innerHTML = '<h1 class="page-title">' + t('history') + ' <span class="year-span">' +
 Math.min(...years) + '–' + Math.max(...years) + '</span></h1><div class="tabs">' +
 ['count','rate'].map(m => '<a class="' + (m === mode ? 'active' : '') + '" href="' + routeLink('history',m) + '">' + t(m) + '</a>').join('') +
 '</div>' + list(games,mode);
 wireList(games);
}
function champions(mode) {
 const seasons = db.seasons.slice().sort((a,b) => b.year-a.year);
 const leaders = seasons.flatMap(s => s.games.filter(g => g.rank === 1));
 const bars = mode === 'rate' ? g => g.rate : g => 100*g.wins/Math.max(1,...leaders.map(x => x.wins));
 el('main').innerHTML = heading('champions') +
 '<div class="section-head"><h2>' + t('chart') + '</h2><div class="tabs">' +
 ['count','rate'].map(m => '<a class="' + (m === mode ? 'active' : '') + '" href="' + routeLink('champions',m) + '">' + t(m) + '</a>').join('') +
 '</div></div><div class="panel chart">' + leaders.map(g => '<div class="chart-row"><a href="' + gameLink(g) + '">' +
 g.season + '</a>' + meter(bars(g)) + '<span>' + (mode === 'rate' ? percent(g.rate) : g.wins) + '</span></div>').join('') +
 '</div><div class="cards">' + leaders.map(g => '<article class="panel card">' + image(g,'thumb') +
 '<div class="eyebrow">🏆 ' + g.season + '</div><h3><a href="' + gameLink(g) + '">' + awardName(g) + '</a></h3>' +
 '<span class="muted">' + g.wins + ' / ' + g.total + ' · ' + percent(g.rate) + '</span></article>').join('') + '</div>';
}
function organizations(page) {
 const teams = new Map();
 const field = page === 'studio' ? 'developers' : 'publishers';
 for (const g of all()) {
  for (const company of new Set(g[field] || [])) {
   const id = company.toLowerCase();
   const team = teams.get(id) || {company,wins:0,games:0};
   team.wins += g.wins;
   team.games++;
   teams.set(id,team);
  }
 }
 const ranked = Array.from(teams.values()).sort((a,b) => b.wins-a.wins || a.company.localeCompare(b.company));
 let rank = 0;
 let before;
 el('main').innerHTML = heading(page) + scopeTools(page, 'all') + '<p class="notice">' + t('credit') +
 '</p><div class="panel">' + (ranked.map((team,i) => {
  if (team.wins !== before) rank = i+1;
  before = team.wins;
  return '<div class="outlet"><b>' + rank + ' · ' + html(team.company) + '</b><span>' + team.wins + ' ' +
  t('count') + ' · ' + team.games + ' ' + t('games') + '</span></div>';
 }).join('') || '<p class="empty">' + t('empty') + '</p>') + '</div>';
}
function compare() {
 const games = picks.map(id => all().find(g => gameKey(g) === id)).filter(Boolean);
 el('main').innerHTML = heading('compare') + '<p class="notice">' + t('select') + '</p><div class="cards">' +
 games.map(g => '<article class="panel card">' + image(g,'thumb') + '<p class="muted">' + g.season +
 '</p><h2><a href="' + gameLink(g) + '">' + awardName(g) + '</a></h2>' + metricSet(g) +
 '<p class="muted">#' + g.rank + ' · ' + t('historical') + ' #' + g.historic + '</p><button data-remove="' + gameKey(g) + '">' +
 t('remove') + '</button></article>').join('') + '</div>';
 el('main').querySelectorAll('[data-remove]').forEach(button => button.onclick = () => {
  picks = picks.filter(p => p !== button.dataset.remove);
  save('picks',picks);
  compare();
 });
}
function ruleText(a) {
 const r=a.rule;
 const label=r?.category?ballotLabel(r.category):'';
 const verified=!!r?.verified;
 const inherited=r?.status==='inherited';
 const caption=inherited?['规则继承','規則繼承','Inherited rule'][lang]:verified?t('direct'):
  r?.status==='historical'?t('historyLabel'):r?.status==='preliminary'?t('preliminary'):t('awaiting');
 const note=inherited?[
  ['沿用同一机构、同一奖项的规则，未单独核实本届。','沿用同一機構、同一獎項的規則，未單獨核實本屆。','This ballot uses an established rule. This edition was not independently checked.'][lang],
  [r.sourceYear,['规则依据','規則依據','Rule checked'][lang],r.sourceChecked].filter(Boolean).join(' · '),
  r.voters,r.method,r.basis,r.bindingBasis,r.quote?'“'+r.quote+'”':''].filter(Boolean).map(html).join('<br>'):
  verified?[r.award,r.voters,r.method,r.weight,r.summary,r.basis,
  r.quote?'“'+r.quote+'”':'',r.checked].filter(Boolean).map(html).join('<br>'):
  html(!r?.category?['类别待确认，仍计入总数。','類別待確認，仍計入總數。','Unclassified. Included in overall totals.'][lang]:
   [r.reason||'暂定分类，评选方式待核实。','暫列此類，評選方式仍待核實。','Included provisionally. Voting rules are under review.'][lang]);
 const evidence=(verified||inherited)?[...new Set([r.evidence,...(r.links||[])])].filter(x=>url(x)):[];
 const refs=evidence.map((link,i)=>'<a target="_blank" rel="noopener noreferrer" href="'+url(link)+'">'+
   ['证据','證據','Evidence'][lang]+' '+(i+1)+' ↗</a>').join(' · ');
 return '<details style="white-space:normal;overflow-wrap:anywhere"><summary style="cursor:pointer">'+
  [['评选规则','評選規則','Voting rules'][lang],label,caption].filter(Boolean).join(' · ')+
  '</summary><small class="muted">'+note+'</small>'+(refs?'<br>'+refs:'')+'</details>';
}
function awardRows(items) {
 if (!items.length) return '<p class="empty">'+t('empty')+'</p>';
 return items.map(item => '<div class="outlet"><span><b>' + html(item.a.outlet) + '</b> <small class="muted">' + html(item.a.country) +
 (!item.a.rule && (item.g.developerRows || []).includes(item.index) ? ' · ' + t('developerChoice') : '') +
 '</small><br><a href="' + gameLink(item.g) + '">' + awardName(item.g) + '</a>'+ruleText(item.a)+'</span><span>' +
 (url(item.a.url) ? '<a href="' + url(item.a.url) + '" target="_blank" rel="noopener noreferrer">' + t('link') + ' ↗</a>' : t('unknown')) +
 '</span></div>').join('') || '<p class="empty">' + t('empty') + '</p>';
}
async function gameDetail(scope, year, id, version) {
 const s = seasonFor(year,scope);
 const g = s && s.games.find(item => item.id === id);
 if (!g) {
  el('main').innerHTML = '<p>' + t('empty') + '</p>';
  return;
 }
 const facts = [['rank','#'+g.rank],['historical','#'+g.historic],['release',g.release],['studio',(g.developers || []).join(' · ')],
 ['publisher',(g.publishers || []).join(' · ')],['updated',time(g.updated)]];
 el('main').innerHTML = '<a href="' + routeLink('year',year) + '">← ' + t('back') + '</a><div class="stack">' + hero(g,true) +
 '</div><dl class="detail-meta">' + facts.map(([label,value]) => '<div><dt>' + t(label) + '</dt><dd>' + html(value || '—') +
 '</dd></div>').join('') + '</dl>' +
 '<p class="audit-method">'+categoryNote(s.categoryTotals)+'</p><div id="game-trend"></div><div class="section-head"><h2>' + t('sources') +
 '</h2>'+ballotPicker()+'</div><div class="panel" id="awards">' + t('pending') + '</div>';
 showGameTrend(g, version);
 try {
  const detail = await loadSeason(s);
  if (version !== token) return;
  const items=detail.games.find(x=>x.id===id).awards.map((a,index)=>({a,g,index}));
  const draw=()=>{el('awards').innerHTML=awardRows(items.filter(({a})=>matchesBallot(a)));};
  el('ballot').onchange=draw;
  draw();
 } catch (_) { if (version === token) el('awards').textContent = t('error'); }
}
async function sources(year, version) {
 const season = preferred(year) || preferred(latestYear());
 const options = db.seasons.slice().sort((a,b) => b.year-a.year || a.scope.localeCompare(b.scope));
 el('main').innerHTML = heading('sources') + '<div class="tools"><select id="source-year" aria-label="' + t('origin') + '">' +
 options.map(s => '<option value="' + s.year + '"' + (s === season ? ' selected' : '') + '>' + s.year + '</option>').join('') + '</select><input type="search" id="outlet" aria-label="' + t('outlet') +
 '" placeholder="' + t('outlet') + '">'+ballotPicker()+'</div>' + auditNote()+'<div class="panel" id="awards">' + t('pending') + '</div>';
 el('source-year').onchange = event => { location.hash = '#sources/' + event.target.value; };
 if (!season) return;
 try {
  const detail = await loadSeason(season);
  if (version !== token) return;
  const items = detail.games.flatMap(game => {
   const g = season.games.find(row => row.id === game.id);
   return game.awards.map((a,index) => ({g,a,index}));
  })
   .sort((a,b) => a.a.outlet.localeCompare(b.a.outlet));
  const draw = () => {
   const q = el('outlet').value.trim().toLowerCase();
   el('awards').innerHTML = awardRows(items.filter(({a}) => matchesBallot(a) && (a.outlet + ' ' + a.country).toLowerCase().includes(q)));
  };
  el('outlet').oninput = draw;
  el('ballot').onchange = draw;
  draw();
 } catch (_) { if (version === token) el('awards').textContent = t('error'); }
}
async function showGameTrend(game, version) {
 try {
  const deltas = (await fetchData('changes.json')).filter(c => c.scope === game.scope && c.year === game.season);
  if (version !== token) return;
  const points = deltas.slice(0,12).reverse().map(c => ({time:c.time, total:c.total, wins:c.leaders && c.leaders[game.id]}))
   .filter(c => typeof c.wins === 'number');
  if (!points.length) points.push({ time:game.updated, total:game.total, wins:game.wins });
  el('game-trend').innerHTML = '<div class="section-head"><h2>' + t('gameTrend') + '</h2></div><div class="panel">' +
   points.map(c => '<div class="outlet"><span>' + html(time(c.time)) + '</span><span>' + c.wins + ' / ' + c.total +
    ' · ' + percent(c.wins * 100 / c.total) + meter(c.wins * 100 / c.total) + '</span></div>').join('') + '</div>';
 } catch (_) {}
}
async function showChanges(season) {
 const version = token;
 try {
  const changes = (await fetchData('changes.json')).filter(c => c.scope === season.scope && c.year === season.year);
  if (!changes.length || version !== token) return;
  el('main').insertAdjacentHTML('beforeend','<section><div class="section-head"><h2>' + t('timeline') + '</h2></div><div class="panel">' +
   changes.slice(0,8).map(c => '<div class="outlet"><span>' + html(time(c.time)) + '</span><span>' +
    (c.initial ? t('initial') + ' · ' + c.total + ' ' + t('total') :
     c.added.length + ' ' + t('added') + ' · ' + c.added.slice(0,6).map(item => html(item[1])).join(' / ')) + '</span></div>').join('') + '</div></section>');
 } catch (_) {}
}
function render() {
 const version = ++token;
 try { route = location.hash.slice(1).split('/').map(decodeURIComponent); } catch (_) { route = []; }
 const [page = '', first, second, third] = route;
 document.documentElement.lang = ['zh-CN','zh-TW','en'][lang];
 document.querySelectorAll('[data-t]').forEach(node => { node.textContent = t(node.dataset.t); });
 el('nav').innerHTML = ['year','history','champions','studio','publisher','compare','sources'].map(p =>
 '<a class="' + (p === (page === 'game' || !page ? 'year' : page) ? 'active' : '') + '" href="' + routeLink(p) + '">' + t(p) + '</a>').join('');
 if (url(db.bilibili)) { el('bili').href = db.bilibili; el('bili').hidden = false; }
 const mode = second === 'rate' ? 'rate' : 'count';
 if (page === 'game') gameDetail(first, Number(second), third, version);
 else if (page === 'history') historicalRankings(first === 'rate' ? 'rate' : mode);
 else if (page === 'champions') champions(first === 'rate' ? first : mode);
 else if (page === 'studio' || page === 'publisher') organizations(page);
 else if (page === 'compare') compare();
 else if (page === 'sources') sources(Number(second || first), version);
 else {
  if (page === 'year' && second) window.history.replaceState(null,'',routeLink('year',Number(first) || db.current));
  showYear(Number(first) || latestYear());
 }

}
el('main').addEventListener('error', event => {
 const img = event.target;
 if (!(img instanceof HTMLImageElement)) return;
 if (img.classList.contains('thumb')) img.outerHTML = placeholder(img.dataset.initials);
 else img.remove();
}, true);
el('language').value = lang;
el('language').onchange = event => {
 lang = Number(event.target.value);
 save('language-v2',lang);
 if (db) render();
};
window.addEventListener('hashchange', () => { if (db) render(); });
fetchData('index.json').then(data => { db = data; render(); }).catch(() => { el('main').textContent = t('error'); });
