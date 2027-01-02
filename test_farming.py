import unittest
from math import fsum
import farming as f

class TestFarming(unittest.TestCase):
    def test_published_totals(self):
        self.assertEqual(sum(map(lambda r:sum(r.values()),f.main_counts['gi'])),1747)
        self.assertEqual(sum(f.lines['gi']),1373*3+373*4)
        self.assertEqual(sum(f.lines['hsr']),8486)
        self.assertEqual(f.main_rate('hsr',3,'SPD'),41/438)
        self.assertAlmostEqual(7*f.main_rate('gi',3,'Pyro DMG'),113/353)
        self.assertEqual(f.main_rate('gi',3,'Physical DMG'),17/353)

    def test_weight_recovery(self):
        for game,keys in f.names.items():
            fitted=f.fitted(game)
            self.assertAlmostEqual(sum(fitted),1)
            expected=[0.]*len(keys)
            for slot in f.main_counts[game]:
                for name,n in slot.items():
                    ex=keys.index(name) if name in keys else -1
                    for j,dist in enumerate(f.draws(fitted,ex),1):
                        self.assertAlmostEqual(fsum(dist.values()),1)
                        if j<3:continue
                        for mask,p in dist.items():
                            self.assertEqual(mask.bit_count(),j)
                            if ex>=0:self.assertFalse(mask&(1<<ex))
                            for i in range(len(keys)):
                                if mask&(1<<i):expected[i]+=p*n*(f.four[game] if j==4 else 1-f.four[game])
            for x,y in zip(expected,f.lines[game]):
                self.assertAlmostEqual(x/sum(expected),y/sum(f.lines[game]),places=6)

    def test_rolls(self):
        for game in f.names:
            dist=f.rolls(game,((1.,False),)*4)
            self.assertAlmostEqual(fsum(dist.values()),1)
            self.assertEqual(max(dist),9*1200)
            self.assertAlmostEqual(dist[9*1200],f.four[game]/(4 if game=='gi' else 3)**9)
            self.assertAlmostEqual(f.rolls(game,((0.,False),)*4)[0],1)

    def test_slot_and_pool(self):
        self.assertAlmostEqual(f.collection([.5,.5]),3)
        self.assertAlmostEqual(f.collection([.2]*5),5*sum(1/i for i in range(1,6)))
        gear=[None,20,'',['HP'],[['CRIT Rate','',3,11.67]],5]
        w={'CRIT Rate':1}
        x=f.estimate('gi',0,gear,w)
        self.assertLessEqual(x['perSlot'],x['near'])
        self.assertIsNone(f.report('gi',{'gear':{'0':gear}},w)['expected'])
        gear[4]=[]
        self.assertAlmostEqual(f.estimate('gi',0,gear,w)['perSlot'],1)
        gear[5]=4
        self.assertIsNone(f.estimate('gi',0,gear,w))

    def test_budget(self):
        curves=[lambda x:1 if x<1 else .5 if x<2 else 0]*5
        m=f.match_budget(curves,18)
        self.assertAlmostEqual(m['fraction'],1)
        self.assertLess(m['lower'],18)
        self.assertGreater(m['upper'],18)
        for target in [1,100,None,float('nan')]:self.assertIsNone(f.match_budget(curves,target))
