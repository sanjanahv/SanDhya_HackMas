"""Only mocked transport is permitted in this suite."""
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import requests
import cloud_budget as budget
import openai_tools as ai

class CloudControls(unittest.TestCase):
    def setUp(self):
        sandbox=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'tmp')
        self.addCleanup(sandbox.cleanup)
        env=patch.dict(os.environ,FLOW_DATA=sandbox.name,OPENAI_API_KEY='fake',FLOW_CLOUD_DAILY_CALLS='0',
                       FLOW_CLOUD_MAX_OUTPUT_TOKENS='128',FLOW_CLOUD_DAILY_TOKENS='55')
        env.start()
        self.addCleanup(env.stop)
        transport=patch.object(ai.requests,'post')
        self.send=transport.start()
        self.addCleanup(transport.stop)
        self.addCleanup(setattr,budget,'failed',False)
        self.send.return_value.json.return_value=dict(status='completed',usage=dict(total_tokens=56),
            output=[dict(type='function_call',name='local',arguments='{}')])

    def test_default_disabled(self):
        with self.assertRaises(ValueError):ai.plan('list')
        self.assertFalse(self.send.called)
        self.assertFalse(budget.path().exists())

    def test_token_stop_and_masking(self):
        os.environ['FLOW_CLOUD_DAILY_CALLS']='3'
        self.assertEqual(ai.plan('Ask 0000000000 for details')[0],'local')
        payload=self.send.call_args.kwargs['json']
        self.assertNotIn('0000000000',str(payload))
        self.assertEqual(payload['max_output_tokens'],128)
        self.assertFalse(payload['store'])
        self.assertIn('56 reported tokens',budget.status())
        with self.assertRaises(RuntimeError):ai.plan('retry')
        self.assertEqual(self.send.call_count,1)

    def test_legacy_budget_rate_limit_and_timeout(self):
        os.environ['FLOW_CLOUD_DAILY_CALLS']='3'
        with sqlite3.connect(budget.path()) as db:
            db.execute('CREATE TABLE usage(day TEXT PRIMARY KEY, attempts INTEGER NOT NULL)')
            db.execute('INSERT INTO usage VALUES (?,1)',(budget.day(),))
        db.close()
        self.send.side_effect=[requests.Timeout(),requests.HTTPError('429')]
        with self.assertRaises(requests.Timeout):ai.plan('lookup')
        self.assertIn('Service unavailable',budget.status())
        with self.assertRaises(requests.HTTPError):ai.plan('lookup')
        with self.assertRaises(RuntimeError):ai.plan('lookup')
        self.assertIn('Budget exhausted',budget.status())
        self.assertEqual(self.send.call_count,2)
