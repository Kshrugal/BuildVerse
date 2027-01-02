"""Several visitors using the same UID at once must never see each other's builds.

Runs different rosters, characters and team edits for one UID in parallel through the
hosted HTTP handler and checks every answer matches a serial run of its own request.
Needs the engines (run after setup-engines.sh or inside the Docker image)."""
import os, json, copy, tempfile, threading, unittest, urllib.request
from concurrent.futures import ThreadPoolExecutor
os.environ.setdefault('BUILDVERSE_CACHE',tempfile.mkdtemp(prefix='buildverse-test-'))
import server, combat, benchmark
from unittest.mock import patch

UID='600000001'
class ConcurrencyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.was=server.hosted
        server.hosted=True
        server.Limiter.rules=dict(server.Limiter.rules,sim=(10**6,60),load=(10**6,60))
        server.Handler.log_message=lambda *a:None
        cls.httpd=server.Server(('127.0.0.1',0),server.Handler)
        cls.url='http://127.0.0.1:%d'%cls.httpd.server_port
        server.origins.add(cls.url)
        threading.Thread(target=cls.httpd.serve_forever,daemon=True).start()
    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        server.hosted=cls.was
    def post(self,path,body):
        req=urllib.request.Request(self.url+path,json.dumps(body).encode(),{'Content-Type':'application/json','Origin':self.url})
        with urllib.request.urlopen(req,timeout=300) as r:return json.loads(r.read())
    def test_same_uid_in_parallel(self):
        sample=combat.eng/'fribbels/src/data/sample-save.json'
        if not sample.is_file():self.skipTest('Fribbels sample save not installed')
        save=json.loads(sample.read_text())
        other=copy.deepcopy(save)
        for x in other['characters']:x['form']['characterEidolon']=6 if x['form'].get('characterEidolon',0)<6 else 0
        a=self.post('/import/hsr/'+UID,save)
        b=self.post('/import/hsr/'+UID,other)
        self.assertNotEqual(a['session'],b['session'])
        ranks={s['session']:{c['id']:c['rank'] for c in s['chars']} for s in (a,b)}
        requests=[]
        for roster in (a,b):
            for c in roster['chars'][:3]:
                base=dict(cid=c['id'],choice='default',session=roster['session'])
                requests.append(base)
                first=self.post('/simulate/hsr/'+UID,base)['sim']
                if 'members' in first and len(first['members'])==4:
                    members=[dict(m) for m in first['members']]
                    members[1]['rank']=6 if members[1].get('rank',0)<6 else 0
                    requests.append(dict(base,edit=dict(members=members,actions='')))
        self.assertGreaterEqual(len(requests),8)
        server.sims.clear()
        expected=[self.post('/simulate/hsr/'+UID,r) for r in requests]
        server.sims.clear()
        for _ in range(2):
            with ThreadPoolExecutor(len(requests)) as pool:
                got=list(pool.map(lambda r:self.post('/simulate/hsr/'+UID,r),requests))
            for r,want,have in zip(requests,expected,got):
                self.assertEqual(have,want,r)
                self.assertEqual(have['character']['id'],r['cid'])
                self.assertEqual(have['character']['rank'],ranks[r['session']][r['cid']])
                if r.get('edit'):self.assertEqual([m['rank'] for m in have['sim']['members']][1],r['edit']['members'][1]['rank'])
        # The two rosters differ only in eidolons, and each session kept its own.
        self.assertNotEqual(expected[0]['character']['rank'],next(e for r,e in zip(requests,expected) if r['session']==b['session'] and r['cid']==requests[0]['cid'])['character']['rank'])
    def test_cached_results_are_copies(self):
        server.sims.put('k',dict(members=[1,2]))
        server.sims.get('k')['members'].append(3)
        self.assertEqual(server.sims.get('k'),dict(members=[1,2]))
    def test_gcsim_runs_do_not_share_files(self):
        # Other audits or the desktop app can have active gcsim jobs.
        # Only check for leaks in the directory belonging to this test.
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        setting=patch.object(tempfile,'tempdir',tmp.name)
        setting.start()
        self.addCleanup(setting.stop)
        jobs=[]
        for group in list(combat.templates.values())[:6]:
            i,_,team,text=group[0]
            # This checks file isolation and seed agreement across six processes.
            # Keep the burst bounded on small builders. Full scoring tests use 1,000.
            self.assertIn('iteration=1000',text)
            jobs.append((text.replace('iteration=1000','iteration=48'),team[i]))
        serial=[combat.run_gc(t,n)['damage'] for t,n in jobs]
        with ThreadPoolExecutor(len(jobs)) as pool:
            parallel=list(pool.map(lambda j:combat.run_gc(*j)['damage'],jobs*2))
        for have,want in zip(parallel,serial*2):self.assertAlmostEqual(have,want,delta=want*1e-9)   # gcsim sums in worker order
        self.assertFalse([p for p in os.listdir(tempfile.gettempdir()) if p.startswith('buildverse-gc-')])
class ParallelBenchmarkTests(unittest.TestCase):
    def test_parallel_runs_keep_scores(self):
        raw=json.loads((combat.root/'fixtures/amber.json').read_text())
        info=raw['avatarInfoList'][0]
        c=server.genshin(raw)['chars'][0]
        scores=[]
        for n in (1,3):
            with patch.object(benchmark,'PARALLEL',n):
                out=combat.gi(c,info,'',None)
            scores.append((out.get('score'),out.get('benchmark'),out.get('mains')))
        self.assertAlmostEqual(scores[0][0],scores[1][0],places=9)
        self.assertAlmostEqual(scores[0][1],scores[1][1],places=6)
        self.assertEqual(scores[0][2],scores[1][2])
if __name__=='__main__':unittest.main()
