"""Fast guardrails for the actual scoring path. No public player profiles."""
import unittest
from collections import Counter
from unittest.mock import patch

import benchmark as bm
import combat


class TestCalibration(unittest.TestCase):
    def test_starting_lines(self):
        for mains in (['hp','atk','er','electro%','cr'],['hp','atk','em','em','em']):
            seed=bm.plan(mains,dict.fromkeys(bm.high,1))
            totals=set()
            for p in bm.replacements(mains,seed):
                for main,line in zip(mains,p):
                    self.assertNotIn(main,line)
                    self.assertEqual(len(line),4)
                    self.assertEqual(sum(line.values()),9)
                    self.assertTrue(all(1<=n<=6 for n in line.values()))
                totals.add(tuple(sorted(sum(p,Counter()).items())))
            self.assertGreater(len(totals),1)
            self.assertEqual(len(totals),len(list(bm.replacements(mains,seed))))

    def test_stalled_baseline(self):
        main=['hp','atk','hp%','hydro%','cd']
        bad=dict(duration=100,timing=[dict(waits={'insufficient_energy':19})])
        good=dict(duration=100,timing=[])
        new,zero=bm.sustainable_mains(main,bad,lambda m:good)
        self.assertEqual(new,['hp','atk','er','hydro%','cd'])
        self.assertIs(zero,good)
        self.assertEqual(main[2],'hp%')
        self.assertEqual(bm.sustainable_mains(main,bad,lambda m:bad),(main,bad))
        self.assertEqual(bm.sustainable_mains(main,good,lambda m:self.fail()),(main,good))

    def test_er_fallback_cannot_lower_upper_anchors(self):
        main=['hp','atk','hp%','hydro%','cd']
        probes=[]
        def run(text,n,batch=0):
            if n==1000:probes.append((batch,text))
            stalled=batch==2 and 'er=' not in text
            return dict(damage={2:100,3:200,4:300}.get(batch,150),sd=0,n=n,
                        duration=90,timing=[dict(waits={'insufficient_energy':20 if stalled else 0})])
        with patch.object(bm,'PARALLEL',1),patch.object(bm,'main_choices',return_value=main):
            result=bm.evaluate('unit',[],'hydro',run,dict(damage=240,n=1000,sd=0),'')
        self.assertEqual(result['zeroMains'][2],'er')
        self.assertEqual(result['mains'],main)
        self.assertEqual(result['score'],140)
        self.assertEqual(sum(batch==2 for batch,_ in probes),2)
        for batch,text in probes:
            if batch>2:self.assertIn('hp%=',text)

    def test_energy_threshold(self):
        gains=dict.fromkeys(bm.high,0.)
        gains['hp%']=.08
        def weight(without):
            return bm.auto_weights(bm.balanced_gains(gains,100,without,2))
        self.assertEqual(weight(100)['Energy Recharge'],0)
        self.assertEqual(weight(98)['Energy Recharge'],.5)
        self.assertEqual(weight(30)['HP%'],1)
        self.assertEqual(weight(30)['Energy Recharge'],1)
        self.assertEqual(gains['er'],0)

    def test_piece_and_sim_use_same_rolls(self):
        sub=['CRIT DMG','15.5%',2,15.5]
        self.assertEqual(combat.verified_units(sub,[501224,501224]),2)
        self.assertEqual(combat.exact_rolls(sub,[501224,501224]),15.54)
        for ids in ([501224],[501221,501221],[501224,991224],[]):
            self.assertIsNone(combat.verified_units(sub,ids))
            self.assertEqual(combat.exact_rolls(sub,ids),15.5)

    def test_same_gear_never_gains_from_stronger_ceiling(self):
        for score in range(201):
            damage=100+score
            self.assertAlmostEqual(bm.scale(damage,100,200,300),score)
            self.assertLessEqual(bm.scale(damage,100,200,310),score+1e-9)
        self.assertEqual(bm.scale(240,100,200,300),140)

    def test_incumbent_survives_misleading_short_sim(self):
        # The expanded search looks better during screening but loses on final seeds.
        main=['hp','atk','er','electro%','cd']
        screened=[]
        final=[]
        def run(text,n,batch=0):
            value={2:100,3:200,4:300}.get(batch,150)
            if batch==8:
                screened.append(text)
                if text!=screened[0]:value=999
            if batch==4:
                final.append(text)
                if text!=screened[0]:value=260
            return dict(damage=value,sd=0,n=n,duration=90,timing=[])
        with patch.object(bm,'PARALLEL',1),patch.object(bm,'main_choices',return_value=main):
            data=bm.evaluate('unit',[],'electro',run,dict(damage=240,n=1000,sd=0),'')
        self.assertEqual(len(final),2)
        self.assertEqual(final[-1],screened[0])
        self.assertEqual(data['max'],300)
        self.assertEqual(data['score'],140)
        self.assertEqual(sum(sum(p.values()) for p in data['allocations']['ceiling']),45)
