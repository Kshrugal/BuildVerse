"""Persistent sim cache: keys, privacy, fallbacks and the memory -> GCS -> sim order."""
import json, copy, unittest
from unittest.mock import patch
import server, simcache, combat

class SimCacheTests(unittest.TestCase):
    def setUp(self):
        self.raw=json.loads((combat.root/'fixtures/saber.json').read_text())
        server.sims.clear()
    def key(self,c=None,raw=None,edit=None,choice='default',role='dps'):
        return simcache.key('hsr',c or {'id':'1014','name':'Saber'},raw or self.raw,edit,choice,role)
    def test_key_covers_the_build_and_ignores_lookup_details(self):
        base=self.key()
        self.assertEqual(base,self.key(c={'id':'1014','name':'Saber','seen':123,'origin':'UID','member':{'unit':'1014'}}))
        changed=copy.deepcopy(self.raw)
        changed['relics'][0]['sub_affix'][0]['value']+=0.001
        self.assertNotEqual(base,self.key(raw=changed))
        self.assertNotEqual(base,self.key(choice='team0'))
        self.assertNotEqual(base,self.key(role='buffer'))
        self.assertNotEqual(base,self.key(edit={'members':[]}))
        with patch.object(simcache,'SCORING_VERSION','2'):
            simcache.salt.cache_clear()
            self.assertNotEqual(base,self.key())
        simcache.salt.cache_clear()
        self.assertRegex(base,'^[0-9a-f]{64}$')
    def test_off_without_a_bucket(self):
        with patch.object(simcache,'bucket',''), patch.object(simcache,'_download') as down:
            self.assertIsNone(simcache.get('x'))
            self.assertIsNone(simcache.put('x',{}))
            down.assert_not_called()
    def test_memory_then_storage_then_sim(self):
        store={}
        def down(k):
            if k not in store:raise OSError('404')
            return json.loads(store[k])
        def up(k,body):store[k]=body.decode()
        packed=json.dumps([{'id':'1014','seen':1},self.raw,None])
        put=simcache.put
        def wait(k,result):
            thread=put(k,result)
            if thread:thread.join(5)
        with patch.object(simcache,'bucket','test-bucket'), patch.object(simcache,'_download',down), patch.object(simcache,'_upload',up), patch.object(simcache,'put',wait):
            first=server.simulate('hsr',packed,'default')
            self.assertEqual(len(store),1)
            stored=next(iter(store.values()))
            self.assertNotIn('623978185',stored)
            server.sims.clear()
            with patch.object(combat,'starrail',side_effect=AssertionError('should come from storage')):
                again=server.simulate('hsr',json.dumps([{'id':'1014','seen':2},self.raw,None]),'default')
            self.assertEqual(again['score'],first['score'])
    def test_storage_failure_runs_the_sim(self):
        def broken(*a):raise OSError('down')
        with patch.object(simcache,'bucket','test-bucket'), patch.object(simcache,'_download',broken), patch.object(simcache,'_upload',broken):
            out=server.simulate('hsr',json.dumps([{},self.raw,None]),'default')
        self.assertGreater(out['score'],0)
    def test_pins_match_the_build_scripts(self):
        for script in ('setup-engines.sh','docker/build-engines.sh'):
            text=(combat.root/script).read_text()
            self.assertIn(simcache.GCSIM_COMMIT,text)
            self.assertIn(simcache.FRIBBELS_COMMIT,text)
if __name__=='__main__':unittest.main()
