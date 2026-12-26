from collect import *
from recover import norm
import unicodedata
terms={
'developer':r'(?:vot\w*|chosen|judged|picked|rated|selected|poll\w*|survey\w*) (?:by |of |the |a |our |panel of |based on |over |\d+ |industry |game |games |video |video game |other |fellow |professional |international ){1,10}(?:developers|studios|industry (?:experts|professionals)|game creators)|(?:ゲームクリエイター|業界関係者|游戏制作人|游戏开发者|業界著名人|entwicklerjury|jury de professionnels|júri de desenvolvedores|votación de desarrolladores|fellow developers)',
'player':r"(?:voted (?:for )?by (?:you|(?:our |the )?(?:fans|gamers|public|community|readers|players|users|viewers))|(?:readers|fans|viewers|you|players|gamers|users|community) (?:have |had |all |were asked to )?(?:voted|picked|decided|selected|chose|cast (?:their|your) votes)|your votes|votes? (?:of|from) (?:the |our )?(?:public|readers|players|fans|community)|votos? (?:de|dos|de los) (?:lectores|usuarios|jugadores|leitores|público|jogadores)|votad[oa]s? (?:pelos|por (?:nuestros|los))|elegid[oa] por (?:nuestros|los) lectores|(?:lecteurs|joueurs|lectores|leitores|utilisateurs|internautes|giocatori|lettori) (?:ont |hanno |han |que )?(?:voté|élu|choisi|votato|elegido|scelto|escolheram|votaram)|votes? des (?:lecteurs|joueurs|internautes)|Leser (?:haben|wählten)|ihr habt (?:gewählt|abgestimmt)|door (?:onze|de) lezers|czytelni(?:ków|cy) (?:wybrali|zagłosowali)|głosami (?:graczy|czytelników)|читател\w+ (?:проголосовали|выбрали)|голосовани\w+ (?:наших )?(?:читателей|пользователей|игроков)|läsare har röstat|読者投票|ユーザー投票|玩家投票|读者投票|유저 투표|رای کاربران)",
'media':r"(?:(?:our |the |by |entire |editorial |writing |all |of |staff |each |by our )+(?:staff|editors|writers|team|critics|contributors|editorial team|reviewers|journalists) (?:members? |have |has |all |each |were asked to |got together to )?(?:ranked|rank|picked|pick|choose|submit|submitted|voted|cast|selected|agreed|chose|decided|compiled|nominate|nominated|deliberated)|(?:as |games |was )?(?:voted|selected|chosen|picked|ranked|compiled|determined|decided) (?:for )?by (?:the |our |a |team of |panel of |[A-Z][a-z]+ ){0,5}(?:staff|writers|team|editors|critics|journalists|reviewers|contributors)|our staff votes|votos? (?:de la redacción|da redação|de (?:nuestros|los) redactores)|(?:la redacción|nuestros redactores|nuestra redacción|la redazione|la rédaction|redazione|nossa equipe|redação|équipe de rédaction) (?:de \\w+ )?(?:ha |han |a |ont |se |abbiamo )?(?:elegido|votado|voté|votou|escolheu|eleito|élu|choisi|votato|scelto)|von (?:unserer|der) Redaktion (?:gewählt|gekürt)|redakcj\w+ (?:wybrała|wybrali)|голосования редакции|голосования авторов|редакци\w+ (?:выбрала|выбрали)|編集部投票|编辑部投票)"}
patterns={k:re.compile(v,re.I) for k,v in terms.items()}
def textof(u):
    try:return gzip.decompress(path(u,'.txt.gz').read_bytes()).decode('utf8')
    except OSError:return ''
def scan(d,m,fb):
    analysis={}
    for k,r in d.items():
        src=m.get(k,{}).get('link',r['url'])
        direct='www.gameawards.net/' not in src
        sources=list(dict.fromkeys([src]+([fb[k]] if k in fb else [])))
        candidates=[]
        for u in sources:
            st=cached(u)
            if st.get('status')!='200' or not direct:continue
            body=textof(u)
            game=norm(r['game'])
            gameMatch=bool(game and game in norm(body))
            yearMatch=str(r['year']) in body or str(r['year']) in st.get('title','')
            hits={}
            for cat,pattern in patterns.items():
                found=list(pattern.finditer(body))
                if found:hits[cat]=[body[max(0,x.start()-85):x.end()+95] for x in found[:3]]
            candidates.append(dict(u=u,game=gameMatch,year=yearMatch,hits=hits,title=st.get('title','')[:110],lang=st.get('lang'),digest=st.get('digest')))
        primary=cached(src)
        analysis[k]=dict(src=src,status=primary.get('status','queued'),attempts=primary.get('attempts',0),at=primary.get('at'),archive=cached(fb[k]).get('status') if k in fb else None,candidates=candidates)
    return analysis
if __name__=='__main__':
    d=json.loads((ROOT/'inventory.json').read_bytes())
    m=json.loads((ROOT/'resolved.json').read_bytes())
    fb=json.loads((ROOT/'fallback.json').read_bytes()) if (ROOT/'fallback.json').exists() else {}
    findings=scan(d,m,fb)
    save(ROOT/'scan.json',json.dumps(findings,ensure_ascii=False).encode())
    print(collections.Counter(x['status'] for x in findings.values()))
    print(collections.Counter(k for x in findings.values() for z in x['candidates'] for k in z['hits']))

