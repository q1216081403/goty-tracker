import unittest,json,copy
import tempfile
from pathlib import Path
from unittest.mock import patch
from mechanisms import identity,key_for,resolve,catalog
from inventory import inventory,iter_awards,DATA,ROOT
from rules import bindings,protect

class ClassificationTests(unittest.TestCase):
    def test_global_votes(self):
        db=catalog()
        for name,expected in (
            ('The Game Awards 2027 (US)','media'),
            ("The Game Awards (US) (Players' Choice)",'player'),
            ('GDC AWARDS (US)','developer'),
            ("GDC Audience Award (US) (Readers' Choice)",'player'),
            ('Famitsu (JP)','developer'),
            ('ファミ通 超流行りゲー大賞 2027','developer'),
            ("The Game Awards (US) Players’ Voice",'player'),
            ('Famitsu & Dengeki Game Awards 2027 (JP) (Readers Choice)','player'),
        ):
            with self.subTest(name=name):
                key=key_for({'outlet':name},2027,'future',db)
                row=dict(ruleKey=key,status='pending')
                resolve(row,db)
                self.assertEqual(row.get('status'),'inherited',key)
                self.assertEqual(row['inherited'],expected)
                self.assertIsNone(row['checked'])
                self.assertIsNone(row['verified'])
                self.assertTrue(row['sourceId'])
        bafta={'outlet':'BAFTA (UK)'}
        self.assertNotEqual(key_for(bafta,2022,'x',db),key_for(bafta,2023,'y',db))
        self.assertNotIn(identity(dict(bafta,awardType='new ballot')),db['rules'])
        row=dict(ruleKey='US/thegameawards/main',status='verified',verified='player')
        resolve(row,db)
        self.assertNotIn('inherited',row)

    def test_one_discovery(self):
        from probe import run
        rows=[dict(url='https://example.org/'+str(i),ruleKey=key,status='pending',id=str(i),year=2020+i)
              for i,key in enumerate(['one','one','known','old','old','second'])]
        rows[3]['tries']=1
        rows[5]['url']=rows[1]['url']+'#anchor'
        with tempfile.TemporaryDirectory() as directory, patch('probe.collect',return_value={'status':'404'}) as fetch:
            file=Path(directory)/'ledger.json'
            for _ in range(2):run(rows,{'rules':{'known':{}}},file,10)
            self.assertEqual(fetch.call_count,1)
            self.assertEqual(fetch.call_args.args,(rows[1]['url'],))
            from probe import url_id
            self.assertEqual(url_id('https://youtu.be/abc?si=123'),url_id('https://www.youtube.com/watch?v=abc&t=5'))
            self.assertEqual(url_id('https://example.org/1/?utm_source=card#top'),url_id(rows[1]['url']))
            self.assertEqual(set(json.loads(file.read_bytes())),{'one','second'})

    def test_rules_discovery(self):
        from collect import rule_pages,BeautifulSoup
        doc=BeautifulSoup('<a href="/jury">評審</a><a href="/jury#panel">Judges</a><a href="https://outside.test/jury">Voting</a><a href="/vote?choice=1">Vote</a><a href="/regulations">投票</a>','html.parser')
        self.assertEqual(rule_pages(doc,'https://example.org/results'),['https://example.org/jury','https://example.org/regulations'])
    def test_identity_and_protection(self):
        rows=inventory()
        decisions=bindings(ROOT)
        self.assertLessEqual(decisions.keys() & {k for k,a in decisions.items() if a.get("verified")},rows.keys())
        db=catalog()
        independent=json.loads((ROOT/'mechanism-evidence.json').read_bytes())
        self.assertFalse({x['id'] for x in independent.values()} & rows.keys())
        self.assertEqual(len(independent),len({x['id'] for x in independent.values()}))
        references={**decisions,**{x['id']:x for x in independent.values()}}
        self.assertEqual({k for k,v in rows.items() if v['status']=='verified'},
                         (set(decisions)|set(db['annual']))-set(db['heldEvidence']))
        for k,r in rows.items():
            self.assertEqual(k,r['id'])
            if r.get("verified"):
                proof=db['annual'].get(k) or decisions[k]
                self.assertEqual(r["category"],proof["verified"])
                self.assertNotIn(k,db['heldEvidence'])
                self.assertEqual(r['year'],proof['year'])
                self.assertEqual(r['quote'],proof['quote'])
                self.assertEqual(r['evidence'],proof['evidence'])
                self.assertTrue(r["evidence"].startswith(("https://","http://")))
                self.assertTrue(r["quote"])
            elif r['status']=='inherited':
                self.assertIsNone(r.get('verified'))
                self.assertFalse(r.get('checked'))
                self.assertEqual(r['category'],r['inherited'])
                self.assertEqual(r['category'],references[r['sourceId']]['verified'])
                self.assertTrue(r['evidence'])
                self.assertTrue(r['sourceChecked'])
                self.assertEqual(db['rules'][r['ruleKey']]['sourceId'],r['sourceId'])
                self.assertEqual(references[r['sourceId']]['ruleKey'],r['ruleKey'])
            else:
                self.assertIn(r['status'],('historical','preliminary','pending'))
                if r['status']=='pending':self.assertIsNone(r['category'])
                else:self.assertIn(r['category'],('media','player','developer'))
                for f in ('checked','sourceId','evidence','quote','voters','method','sourceChecked'):
                    self.assertIsNone(r.get(f),k)
                label=db['provisional'].get(k)
                if label:
                    self.assertEqual({f:r[f] for f in label},label)
                else:self.assertNotEqual(r['status'],'historical')
                self.assertIsNone(r.get("inherited"))
                self.assertIsNone(r.get("verified"))
                self.assertTrue(r["reason"])
        season=json.loads((DATA/'seasons/era-2026.json').read_bytes())
        protect(season,decisions)
        g=next(g for g in season['games'] if any(k in decisions and decisions[k].get('verified') for k,_ in iter_awards(2026,g)))
        g["awards"].reverse()
        protect(season,decisions)
        g["awards"]=[]
        with self.assertRaises(ValueError):protect(season,decisions)
    def test_independent_reader_and_editor(self):
        row=dict(outlet='One',url='https://example.com')
        game=dict(id='game',awards=[row,dict(row,playerChoice=True)])
        ids=[i for i,_ in iter_awards(2026,game)]
        self.assertNotEqual(ids[0],ids[1])
        self.assertNotEqual(ids[0],next(iter_awards(2025,game))[0])
    def test_counts_and_rank(self):
        for s in json.loads((DATA/'index.json').read_bytes())['seasons']:
            rules=json.loads((DATA/f"rules-{s['scope']}-{s['year']}.json").read_bytes())
            for g in s['games']:
                total=0
                for c in ('media','player','developer','pending'):
                    n=sum((v['category'] or 'pending')==c for v in rules[g['id']])
                    total+=n
                    self.assertEqual(g[c+'Wins'],n)
                    denom=sum(x[c+'Wins'] for x in s['games'])
                    self.assertEqual(s['categoryTotals'][c],denom)
                    if denom:self.assertAlmostEqual(g[c+'Share'],100*n/denom,delta=.000051)
                    else:self.assertIsNone(g[c+'Share'])
                    if n:self.assertEqual(g[c+'Rank'],1+sum(x[c+'Wins']>n for x in s['games']))
                    else:self.assertNotIn(c+'Rank',g)
                self.assertEqual(total,g['wins'])

    def test_progress_from_unique_awards(self):
        from collections import Counter
        rows=inventory()
        doc=json.loads((DATA/'index.json').read_bytes())
        progress=doc['audit']
        states=Counter(x['status'] for x in rows.values())
        self.assertEqual(set(states)-{'verified','inherited','historical','preliminary','pending'},set())
        self.assertEqual(progress['total'],len(rows))
        self.assertEqual(progress['total'],sum(g['wins'] for s in doc['seasons'] for g in s['games']))
        self.assertEqual(progress['direct'],states['verified'])
        self.assertEqual(progress['inherited'],states['inherited'])
        self.assertEqual(progress['pending'],states['pending'])
        self.assertEqual(progress['covered'],states['verified']+states['inherited'])
        for k in ('historical','preliminary'):self.assertEqual(progress[k],states[k])
        self.assertEqual(progress['classified'],sum(r['category'] is not None for r in rows.values()))
        self.assertEqual(progress['classified'],len(rows)-states['pending'])
        self.assertEqual(progress['directPercent'],round(100*states['verified']/len(rows),4))
        self.assertEqual(progress['classificationPercent'],round(100*progress['classified']/len(rows),4))
        self.assertEqual(progress['percent'],round(100*progress['covered']/len(rows),4))
        self.assertEqual(progress['version'],catalog()['checkpoint']['version'])

    def test_scoped_results(self):
        records=inventory()
        self.assertEqual(records['7ebcb2035d42bd411b40']['category'],'media')
        self.assertEqual(records['7ebcb2035d42bd411b40']['status'],'inherited')
        for r in records.values():
            if r['ruleKey'] in ('US/sxswgamingawards/advisory-2014','US/sxswgamingawards/attendees-2015','US/sxswgamingawards/online-2016'):
                self.assertEqual(int(r['ruleKey'][-4:]),r['year'])
            if r['status']=='pending':
                self.assertFalse(r['evidence'])
                self.assertFalse(r['checked'])

