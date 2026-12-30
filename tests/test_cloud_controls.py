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

    def test_review_is_advisory_and_minimal(self):
        from dialogue import review_read
        import json
        os.environ['FLOW_CLOUD_DAILY_CALLS']='8'
        result=dict(kind='records',text='Local result',comparison=[dict(id='PAR-2673')])
        state=dict(clients=[dict(name='Fictional Person')],sites=[dict(id='PAR-2673')])
        def review(operation,focus):
            self.send.return_value.json.return_value=dict(status='completed',output=[dict(type='function_call',
                name='review',arguments=json.dumps(dict(operation=operation,presentation='source',focus=focus)))])
            review_read(result,'Compare area for Fictional Person PAR-2673',state,'en')
        review('identify','area')
        self.assertNotIn('engine',result)
        review('compare','area')
        self.assertEqual(result['focus'],'area')
        self.assertEqual(result['comparison'],[dict(id='PAR-2673')])
        self.assertIn('Local result',result['text'])
        body=str(self.send.call_args.kwargs['json']['input'])
        self.assertNotIn('Fictional',body)
        self.assertNotIn('PAR-2673',body)
        self.assertNotIn('Local result',body)
        review('compare','execute')
        self.assertIn('unavailable',result['warning'])
