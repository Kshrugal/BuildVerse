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

    def test_standard(self):
        # KQM's five-star example totals, before set and weapon effects.
        rolls=Counter(dict.fromkeys(bm.high,2))
        rolls.update({'cr':8,'cd':10,'atk%':2})
        text=bm.stats_line('unit',['hp','atk','er','pyro%','cd'],[rolls],False)
        self.assertIn('atk%=0.1984000',text)
        self.assertIn('cr=0.3310000',text)
        self.assertIn('cd=1.4164000',text)
        self.assertIn('em=39.6400000',text)
        self.assertIn('er=0.6282000',text)
        mains=['hp','atk','em','em','em']
        counts=sum(bm.select_plan(mains,dict(bm.high,em=9999),False),Counter())
        self.assertEqual(sum(counts.values()),40)
        for k in bm.high:
            self.assertGreaterEqual(counts[k],2)
            self.assertLessEqual(counts[k]-2,2*(5-mains.count(k)))

    def test_bounds(self):
        def sim(x,sd=1):return dict(damage=x,n=1000,sd=sd)
        lo,hi=bm.score_bounds(sim(20),sim(10),sim(20),sim(60))
        self.assertLess(lo,100)
        self.assertGreater(hi,100)
        self.assertGreater(100-lo,hi-100)
        self.assertIsNone(bm.score_bounds(sim(15),sim(10),sim(10.01),sim(60)))

    def test_growth(self):
        c,raw=next(accounts.save_gi(good()))
        self.assertEqual(combat.growth_line('amber',c),'')
        c['gear'][0][1]=0
        self.assertIn('hp=4063.',combat.growth_line('amber',c))
        c['gear'][0][5]=4
        c['gear'][0][1]=16
        self.assertEqual(combat.growth_line('amber',c),'')

    def test_weapon_ascension(self):
        base='amber add weapon="skywardharp" refine=1 lvl=80/90;'
        row=dict(unit='amber',weapon='skywardharp',level=80,rank=0,refine=2)
        result,_,_=combat.custom_gi('amber',base,'',['amber'],dict(members=[row]))
        self.assertIn('refine=2 lvl=80/90',result)
        base=base[:-1]+' +params=[stacks=2];'
        def apply(w):return combat.custom_gi('amber',base,'',['amber'],dict(lead=dict(row,weapon=w)))[0]
        self.assertIn('+params=[stacks=2]',apply('skywardharp'))
        self.assertNotIn('params',apply('favoniuswarbow'))

    def test_legal_transfers(self):
        mains=['hp','atk','er','pyro%','cd']
        for perfect in (True,False):
            plan=bm.plan(mains,dict.fromkeys(bm.high,1),perfect)
            moves=list(bm.transfers(mains,plan,perfect))
            self.assertTrue(moves)
            for cand in moves:
                for a,b in zip(plan,cand):
                    self.assertEqual(set(a),set(b))
                    self.assertEqual(sum(a.values()),sum(b.values()))
                    self.assertGreaterEqual(min(b.values()),1)
                if not perfect:
                    for k,v in sum(cand,Counter()).items():self.assertLessEqual(v,2+2*(5-mains.count(k)))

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
    def test_lead_only(self):
        c,raw=next(accounts.save_gi(good()))
        member=accounts.describe('gi',c,raw)
        profile={'_members':{c['id']:member}}
        edit=accounts.validate('gi',{'lead':dict(member,rank=1,refine=3)},c['id'],profile)
        out=combat.gi(c,raw,'7DGgwFBWfcQK',edit)
        self.assertNotIn('error',out)
        self.assertEqual(out['actual']['build']['cons'],1)
        self.assertEqual(out['reference']['build']['weapon']['refine'],3)
        self.assertEqual(len(out['team']),4)
        with self.assertRaises(ValueError):
            accounts.validate('gi',{'lead':dict(member,unit='raiden')},c['id'],profile)

    def test_repeatability(self):
        raw=json.loads((combat.root/'fixtures/amber.json').read_text())
        c=server.genshin(raw)['chars'][0]
        def run():return combat.gi(c,raw['avatarInfoList'][0],'7DGgwFBWfcQK')
        a,b=run(),run()
        for k in ('score','benchmark','baseline','max'):self.assertAlmostEqual(a[k],b[k],places=5)
        self.assertEqual(a['grade'],bm.grade(a['score']))
        self.assertEqual(a['reference']['build']['weapon'],a['ceiling']['build']['weapon'])

if __name__=='__main__':unittest.main()
