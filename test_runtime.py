import json,unittest
from collections import Counter
from unittest.mock import patch
import benchmark as bm
import combat,server,simcache

class RuntimeTests(unittest.TestCase):
    def test_screen_matches_full_engine(self):
        for name,key in [('amber','7DGgwFBWfcQK'),('furina','FM99b9NrCqhk'),('yelan','BnRTdRgLcWnn'),('hutao','DTCWdpMFDJC7')]:
            text=next(row[3] for row in combat.templates[name] if row[1]==key)
            text=text.replace('iteration=1000','iteration=96')
            full=combat.run_gc(text,name,5)
            fast=combat.run_gc(text,name,5,screen=True)
            self.assertEqual(full['n'],96)
            self.assertAlmostEqual(full['damage'],fast['damage'],delta=1e-7)

    def test_reference_cache_input_boundaries(self):
        server.references.clear()
        self.addCleanup(server.references.clear)
        store={}
        args=['test','hydro','level, cons and weapon',['sets and stats'],'party, timing and rotation']
        def call(values):
            return server.reference_cache(*values,lambda:dict(ref=[len(store)]))
        with patch.object(simcache,'get',store.get),patch.object(simcache,'put',lambda k,v:store.update({k:json.loads(json.dumps(v))})):
            call(args)['ref'].append(99)
            self.assertEqual(call(args)['ref'],[0])
            server.references.clear()
            self.assertEqual(call(args)['ref'],[0])
            for i in range(len(args)):
                other=args.copy()
                other[i]='different'
                self.assertNotEqual(call(other)['ref'],[0])
            self.assertEqual(len(store),6)

    def test_advice_and_score_are_not_shared(self):
        memo={}
        def reuse(compute):
            if not memo:memo.update(compute())
            return memo
        def run(gear,n,batch=0):
            return dict(damage=100+(10 if 'hp=' in gear else 0)+(40 if 'second' in gear else 0))
        def stats(d):return dict(damage=d,n=1000,sd=0)
        anchors=dict(zero=stats(100),reference=stats(200),ceiling=stats(300))
        with patch.object(bm,'search',return_value=anchors) as search:
            a=bm.evaluate('a',[],'hydro',run,stats(230),'first',reuse)
            b=bm.evaluate('a',[],'hydro',run,stats(240),'second',reuse)
        self.assertEqual(search.call_count,1)
        self.assertEqual((a['score'],b['score']),(130,140))
        self.assertNotEqual(a['gains'],b['gains'])
        self.assertNotIn('score',memo)
        self.assertNotIn('gains',memo)

    def test_hp_moves_are_legal(self):
        m=['hp','atk','hp%','hydro%','cd']
        pieces=bm.plan(m,dict.fromkeys(bm.high,0)|{'cr':1,'cd':1,'hp%':2,'er':.5})
        initial=sum(pieces,Counter())
        changes=list(bm.hp_moves(pieces))
        self.assertTrue(any(sum(p,Counter())['cd']-initial['cd']>3 for p in changes))
        for candidate in changes:
            for main,before,after in zip(m,pieces,candidate):
                self.assertNotIn(main,after)
                self.assertEqual(set(before),set(after))
                self.assertEqual(sum(after.values()),9)
                self.assertTrue(all(1<=x<=6 for x in after.values()))
        self.assertEqual(initial,sum(pieces,Counter()))
