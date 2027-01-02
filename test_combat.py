import unittest, json, copy, subprocess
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
    def test_combat_stats(self):
        # The sim response carries Fribbels' in-combat stats for the stats panel's Combat view,
        # in the same order as the imported sheet stats.
        raw=json.loads((combat.root/'fixtures/saber.json').read_text())
        default=combat.starrail(raw,'default')
        self.assertEqual(len(default['combat']),10)
        hp,atk,_,spd,cr,cd,*_,dmg=default['combat']
        self.assertEqual(int(hp),3252)
        self.assertEqual(int(atk),7820)
        self.assertAlmostEqual(spd,155.432,places=2)
        self.assertAlmostEqual(cr,0.98684,places=4)
        self.assertAlmostEqual(cd,4.66224,places=4)
        self.assertAlmostEqual(dmg,2.2228,places=4)
        self.assertEqual(int(default['score']*10),1434)
        # Team buffs change the combat stats: Sunday / Tingyun / Huohuo.
        team0=combat.starrail(raw,'team0')
        self.assertEqual(int(team0['combat'][1]),4751)
        self.assertAlmostEqual(team0['combat'][4],1.18684,places=4)
        self.assertNotEqual(team0['combat'],default['combat'])
    def test_relic_grades_match_fribbels(self):
        # score.js must give the same percentage and grade as Fribbels' RelicScorer.
        raw=json.loads((combat.root/'fixtures/saber.json').read_text())
        form=dict(role='dps',avatarId=str(raw['id']),rank=raw['rank'],
            equipment=dict(tid=raw['light_cone']['id'],rank=raw['light_cone']['rank']),
            relicList=[dict(tid=r['id'],level=r['level'],main_affix=r['main_affix'],subAffixList=r['sub_affix']) for r in raw['relics']])
        node=str(combat.eng/'bin/node')
        fribbels=json.loads(subprocess.run([node,str(combat.eng/'fribbels/.leaderboard-build/runLeaderboard.js'),'relics'],
            input=json.dumps(form),text=True,capture_output=True,check=True).stdout.strip().splitlines()[-1])
        c=dict(gear=server.hsr_gear(raw['relics']))
        unit=str(raw['id'])
        script=("const S=require('./public/score.js'),fs=require('fs');const c=JSON.parse(fs.readFileSync(0,'utf8'));"
            "const w=JSON.parse(fs.readFileSync('hsr-weights.json'))[process.argv[1]],m=JSON.parse(fs.readFileSync('hsr-mains.json'))[process.argv[1]];"
            "const s=S.summary('hsr',c,w,m);console.log(JSON.stringify(s.scores.map((n,i)=>[S.fmt(n),s.ratings[i]])))")
        ours=json.loads(subprocess.run([node,'-e',script,unit],input=json.dumps(c),text=True,capture_output=True,check=True,cwd=combat.root).stdout)
        parts=['Head','Hands','Body','Feet','PlanarSphere','LinkRope']
        theirs={r['part']:[f"{r['percent']:.1f}",r['rating']] for r in fribbels}
        self.assertEqual(ours,[theirs[p] for p in parts])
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

class GenericRotationTests(unittest.TestCase):
    def test_stances_come_from_gcsim(self):
        s=combat.stances()
        self.assertEqual(s['raidenshogun'].get('burst'),'raidenburst')
        self.assertIn('skill',s['clorinde'])
        self.assertNotIn('bennett',s)
    def test_generic_rotation(self):
        text=combat.generic_rotation('raidenshogun',['jean','yaemiko','zhongli'])
        self.assertIn('while .raidenshogun.status.raidenburst > 0 { raidenshogun attack; }',text)
        self.assertIn('if .jean.burst.ready { jean burst; }',text)
        self.assertTrue(text.rstrip().endswith('raidenshogun attack;\n}'))
        plain=combat.generic_rotation('bennett',['jean','yaemiko','zhongli'])
        self.assertNotIn('status',plain)

class TestRotationQuality(unittest.TestCase):
    def test_requirements_and_fallback(self):
        units=['amber','diona','rosaria','bennett']
        members=[dict(unit=u,rank=0) for u in units]
        group=[(0,'first',units,'diona char cons=6;'),(0,'other',units,'diona char cons=0;')]
        _,key,_,auto=combat.select_rotation('amber',group,'first',dict(members=members),0)
        self.assertEqual(key,'other')
        self.assertFalse(auto)
        members[1]['unit']='jean'
        _,key,edit,auto=combat.select_rotation('amber',group,'first',dict(members=members),0)
        self.assertTrue(auto)
        self.assertEqual(key,'')
        self.assertEqual(edit['actions'],combat.DEFAULT_ACTIONS)

    def test_energy_gate(self):
        run=dict(duration=100,timing=[dict(waits={'insufficient_energy':3}),dict(waits={'skill_cd':30})])
        self.assertIsNone(combat.rotation_issue([run]))
        run['timing'][1]['waits']['insufficient_stamina']=3
        self.assertIn('5%',combat.rotation_issue([run]))

    def test_generated_rotations(self):
        import re
        for lead in 'raidenshogun hutao clorinde ganyu neuvillette xiao varesa arlecchino zibai yaemiko'.split():
            with self.subTest(lead=lead):
                names=[lead,'zhongli','yaemiko' if lead!='yaemiko' else 'fischl','jean']
                text='options swap_delay=12 iteration=10 workers=2 duration=90;\ntarget lvl=100 resist=0.1 radius=2 pos=0,2.4;\nenergy every interval=480,720 amount=1;\n'
                for n in names:
                    d=combat.templates[n][0][3]
                    text+='\n'.join(re.findall(r'(?im)^\s*'+n+r'\s+(?:char|add)\s*[^;]*;',d))+'\n'
                a=combat.run_gc(text+combat.generic_rotation(lead,names[1:]),lead,1)
                self.assertGreater(a['damage'],0)
                self.assertIsNone(combat.rotation_issue([a]))
                if lead=='raidenshogun':self.assertTrue(any('Musou Isshin' in k for k in a['sources']))

    def test_custom_uses_equipped_set(self):
        raw=json.loads((combat.root/'fixtures/amber.json').read_text())
        c=server.genshin(raw)['chars'][0]
        group=next(g for g in combat.templates['amber'] if g[1]=='7DGgwFBWfcQK')
        members=combat.run_gc(group[3],'amber')['members']
        members[0].update(weapon='skywardharp')
        edit=dict(members=members,actions='2 skill; 3 skill; 4 skill; 1 aim:3')
        out=combat.gi(c,raw['avatarInfoList'][0],group[1],edit)
        self.assertNotIn('error',out)
        self.assertNotIn('score',out)
        self.assertEqual(out['choice'],'manual')
        for k in ['zero','reference','ceiling']:
            self.assertEqual(out[k]['build']['sets'],out['actual']['build']['sets'])
    def test_default_skips_resource_stalls_without_score_selection(self):
        from unittest.mock import patch
        def entry(key):
            return (0,key,[],f'amber char cons=0;\namber add stats atk=311 hp=4780;\nactive {key};')
        choices=list(map(entry,['stalled','good','other']))
        def probe(config,name,batch):
            return dict(duration=90,timing=[dict(waits={'insufficient_energy':10 if 'active stalled;' in config else 0})])
        with patch.object(combat,'run_gc',side_effect=probe) as run:
            result=combat.stable_default(choices,'amber','','pyro',0)
            self.assertEqual(result[0][1],'good')
            self.assertEqual(run.call_count,3)
            self.assertEqual(choices[0][1],'stalled')

if __name__=='__main__':unittest.main()
