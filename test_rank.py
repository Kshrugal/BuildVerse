import unittest,json,copy
import accounts,benchmark as bm,combat,server
from collections import Counter
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch

def good():
    data=dict(format='GOOD',characters=[dict(key='Amber',level=90,ascension=6,constellation=6,talent=dict(auto=10,skill=10,burst=10))],weapons=[dict(key='SkywardHarp',refinement=2,ascension=6,level=90,location='Amber')],artifacts=[])
    for slot,stat in zip(['flower','plume','sands','goblet','circlet'],['hp','atk','atk_','pyro_dmg_','critDMG_']):
        data['artifacts'].append(dict(location='Amber',slotKey=slot,mainStatKey=stat,rarity=5,level=20,setKey='CrimsonWitchOfFlames',substats=[dict(key='critRate_',value=7.8),dict(key='eleMas',value=21)]))
    return data

class RankTests(unittest.TestCase):
    def test_guard(self):
        for score in [-11.2,201]:
            result=bm.guard(dict(score=score,grade='F'))
            self.assertNotIn('score',result)
            self.assertNotIn('grade',result)
            self.assertIn('unranked',result)
        self.assertNotIn('score',bm.guard(dict(score=126.8),'preview'))
        self.assertEqual(bm.guard(dict(score=0))['score'],0)

    def test_auto(self):
        weights=bm.auto_weights({'def%':.12,'cr':.06,'atk%':0})
        self.assertEqual((weights['DEF%'],weights['CRIT Rate'],weights['ATK%']),(1,.5,0))
        self.assertEqual(bm.auto_weights({}),{})
        known=json.loads((combat.root/'hsr-weights.json').read_text())
        self.assertGreater(len(known),100)
        self.assertNotEqual(known['1001'],known['1014'])

    def test_tiers(self):
        for threshold,letter in [(95,'S+'),(100,'SS'),(130,'WTF'),(140,'WTF+'),(150,'AEON')]:
            self.assertEqual(bm.grade(threshold),letter)
        for dmg,score in [(30,0),(50,100),(60,150),(70,200)]:
            self.assertEqual(bm.scale(dmg,30,50,70),score)
    def test_rolls(self):
        for mains in [('hp','atk','em','em','em'),('hp','atk','atk%','pyro%','cd')]:
            for perfect in (True,False):
                for seed in range(10):
                    pieces=bm.plan(mains,bm.high,perfect,seed)
                    for main,piece in zip(mains,pieces):
                        self.assertEqual(len(piece),4)
                        self.assertNotIn(main,piece)
                        self.assertEqual(sum(piece.values()),9 if perfect else 8)
                    if not perfect:self.assertTrue(all(n>=2 for n in sum(pieces,Counter()).values()))
    def test_archive(self):
        with TemporaryDirectory() as d,patch.object(server,'cache',Path(d)):
            c,r=next(accounts.save_gi(good()))
            self.assertEqual(c['weapon'][2],'R2')
            self.assertEqual(len(c['gear']),5)
            self.assertIn('pyro%=0.466',combat.gi_build(c,r)[2])
            server.store('gi','000000000',dict(chars=[c],_source={c['id']:r}),True)
            x=server.read_account('gi','000000000')
            self.assertEqual(x['_members'][c['id']]['talents'],[10,10,10])
            second=copy.deepcopy(c);second['id']='10000002'
            new=server.store('gi','000000000',dict(chars=[second],_source={second['id']:r}))
            self.assertEqual(len(new['chars']),2)
    def test_fribbels_save(self):
        d=json.loads((combat.eng/'fribbels/src/data/sample-save.json').read_text())
        rows=list(accounts.save_hsr(d))
        self.assertEqual(len(rows),len(d['characters']))
        c,r=rows[0]
        self.assertEqual(len(c['gear']),6)
        self.assertTrue(combat.starrail(r,'')['damage']>0)
    def test_equipment(self):
        raw=json.loads((combat.root/'fixtures/saber.json').read_text())
        s=combat.starrail(raw,'default')
        s['members'][0].update(weapon='24000',refine=5)
        out=combat.starrail(raw,'default',dict(members=s['members']))
        self.assertNotEqual(out['damage'],s['damage'])
        self.assertEqual(out['members'][0]['weapon'],'24000')
    def test_repeatability(self):
        raw=json.loads((combat.root/'fixtures/amber.json').read_text())
        c=server.genshin(raw)['chars'][0]
        def run():return combat.gi(c,raw['avatarInfoList'][0],'7DGgwFBWfcQK')
        a,b=run(),run()
        for k in ('score','benchmark','baseline','max'):self.assertAlmostEqual(a[k],b[k],places=5)
        self.assertEqual(a['grade'],bm.grade(a['score']))
        self.assertEqual(a['reference']['build']['weapon'],a['ceiling']['build']['weapon'])

if __name__=='__main__':unittest.main()
