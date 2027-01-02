import unittest, json, copy
import combat, server

class TestCombat(unittest.TestCase):
    def test_saber(self):
        raw=json.loads((combat.root/'fixtures/saber.json').read_text())
        team=dict(members=[dict(unit=u,weapon=w,rank=e,refine=r) for u,w,e,r in [('1014','23045',6,1),('1512','24005',1,5),('1509','23062',1,1),('1217b1','23017',1,1)]])
        custom=combat.starrail(raw,'default',team)
        self.assertEqual(int(custom['score']*10),1434)
        self.assertEqual(custom['grade'],'WTF+')
        self.assertEqual(int(custom['damage']/100),67614)
        self.assertEqual(int(custom['stats']['ATK']),7820)
        self.assertEqual(int(custom['stats']['CRIT DMG']*1000),4662)
        self.assertAlmostEqual(custom['ratio'],100*custom['damage']/custom['benchmark'])
        default=combat.starrail(raw,'default')
        self.assertNotAlmostEqual(default['damage'],custom['damage'])
        self.assertEqual(default['damage'],custom['control']['damage'])
        self.assertEqual(default['benchmark'],custom['control']['benchmark'])
        changed=copy.deepcopy(raw)
        changed['relics'][0]['sub_affix'][1]['count']=1
        changed['relics'][0]['sub_affix'][1]['step']=0
        self.assertLess(combat.starrail(changed,'default',team)['score'],custom['score'])
        raw['relics'].pop()
        with self.assertRaises(combat.Unsupported):combat.starrail(raw,'custom')
    def test_support(self):
        raw=json.loads((combat.root/'fixtures/saber.json').read_text())
        raw.update(id=1304,rank=0)
        raw['light_cone'].update(id=23021)
        d=combat.starrail(raw,'')
        self.assertIn('shield',d['roles'])
        self.assertNotIn('score',d)
        r=combat.starrail(raw,'',role='shield')
        self.assertEqual(r['role'],'shield')
        self.assertGreater(r['damage'],0)
        self.assertLess(r['baseline'],r['benchmark'])
        with self.assertRaises(combat.Unsupported):combat.starrail(raw,'',role='invalid')

    def test_amber(self):
        d=json.loads((combat.root/'fixtures/amber.json').read_text())
        c=server.genshin(d)['chars'][0]
        out=combat.gi(c,d['avatarInfoList'][0],'7DGgwFBWfcQK')
        self.assertNotIn('error',out)
        a,b=out['actual'],out['reference']
        self.assertGreater(out['margin'],0)
        self.assertAlmostEqual(out['ratio'],100*a['damage']/b['damage'])
        self.assertEqual(a['n'],1000)
        self.assertEqual(len(a['timing']),4)
        self.assertAlmostEqual(sum(r['field'] for r in a['timing']),a['duration'],delta=.2)
        self.assertEqual(len(out['gains']),10)
        self.assertAlmostEqual(sum(t['dps'] for t in a['timing']),a['teamDamage'],delta=1)
        self.assertEqual(a['party']['dps']['mean'],a['teamDamage'])
        self.assertEqual(a['members'],b['members'])
        self.assertEqual(a['lead'],'amber')
        self.assertEqual(a['build']['weapon']['name'],'skywardharp')
        for k in ('weapon','talents','cons','level'):
            self.assertEqual(a['build'][k],b['build'][k])
        self.assertNotEqual(a['build']['sets'],b['build']['sets'])
        self.assertAlmostEqual(combat.exact_rolls(['CRIT Rate','',1,3.9],[501204]),3.89)

if __name__=='__main__':unittest.main()
