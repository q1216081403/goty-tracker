import unittest,json,copy
from inventory import inventory,iter_awards,DATA,ROOT
from rules import bindings,protect

class ClassificationTests(unittest.TestCase):
    def test_rules_discovery(self):
        from collect import rule_pages,BeautifulSoup
        doc=BeautifulSoup('<a href="/jury">評審</a><a href="/jury#panel">Judges</a><a href="https://outside.test/jury">Voting</a><a href="/vote?choice=1">Vote</a><a href="/regulations">投票</a>','html.parser')
        self.assertEqual(rule_pages(doc,'https://example.org/results'),['https://example.org/jury','https://example.org/regulations'])
    def test_identity_and_protection(self):
        rows=inventory()
        decisions=bindings(ROOT)
        self.assertLessEqual(decisions.keys() & {k for k,a in decisions.items() if a.get("verified")},rows.keys())
        for k,r in rows.items():
            self.assertEqual(k,r['id'])
            if r.get("verified"):
                self.assertEqual(r["category"],decisions[k]["verified"])
                self.assertTrue(r["evidence"].startswith(("https://","http://")))
                self.assertTrue(r["quote"])
            else:
                self.assertEqual(r["category"],r.get("prior",r["original"]))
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
                for c in ('media','player','developer'):
                    n=sum(v['category']==c for v in rules[g['id']])
                    total+=n
                    self.assertEqual(g[c+'Wins'],n)
                    self.assertAlmostEqual(g[c+'Share'],100*n/g['wins'],delta=.000051)
                    if n:self.assertEqual(g[c+'Rank'],1+sum(x[c+'Wins']>n for x in s['games']))
                self.assertEqual(total,g['wins'])

