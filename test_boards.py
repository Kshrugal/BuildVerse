import base64
import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import leaderboards as lb

UID='000000001'

def response():
    item=dict(calculationId=10,ranking='~1,003',outOf=30000,result=12345,variant=dict(name='150er',displayName='150 ER'))
    return dict(data=[dict(uid=UID,characterId=2,calculations=dict(fit=item,best=item,hidden=dict(item,hidden=True,ranking=5),unranked=None))])

class Boards(unittest.TestCase):
    def test_akasha(self):
        data=lb.akasha(response(),UID)
        self.assertEqual(len(data['2']),1)
        self.assertTrue(data['2'][0]['approx'])
        self.assertEqual(data['2'][0]['rank'],1003)
        self.assertEqual(data['2'][0]['variantId'],'150er')
        with self.assertRaises(ValueError):lb.akasha(response(),'000000002')

    def test_snapshot(self):
        entry=dict(candidateId=lb.candidate(UID,'2'),rank=1,score=1.61)
        board=dict(entries=[entry],totalEntries=5000)
        raw=dict(configs=dict(dps=dict(teamsById={'a|b|c':board})))
        packed=base64.b64encode(gzip.compress(json.dumps(raw).encode())).decode()
        d=dict(generatedAt='2026-01-01',characters={'2':packed})
        r=lb.fribbels(d,UID,'2',{})['boards'][0]
        self.assertEqual(r['mine'],dict(rank=1,score=161))
        self.assertEqual(r['total'],5000)
        self.assertEqual(r['published'],1)
        self.assertIsNone(lb.fribbels(d,'000000002','2',{})['boards'][0]['mine'])
        self.assertFalse(lb.fribbels(d,UID,'3',{})['boards'])

    def test_import_and_cache(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(lb,'CACHE',Path(tmp)), patch.object(lb,'_retry',{}), patch.object(lb,'fetch',return_value=response()) as api:
            a=lb.lookup('gi',UID,'2',{})
            self.assertFalse(a['manual'])
            self.assertEqual(lb.lookup('gi',UID,'2',{}),a)
            api.assert_called_once()
            with patch.object(lb.time,'time',return_value=a['at']+2000):
                api.side_effect=ValueError('Blocked')
                self.assertTrue(lb.lookup('gi',UID,'2',{})['stale'])
                self.assertTrue(lb.lookup('gi',UID,'2',{},response())['manual'])
            lb.forget('gi',UID)
            self.assertFalse(lb.path_for('gi',UID).exists())
