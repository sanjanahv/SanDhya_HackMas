"""In-memory transport and spoken intent tests. Never open a microphone or use a real API."""
import asyncio
import base64
import datetime as dt
import json
import os
from pathlib import Path
import random
import tempfile
import unittest
import uuid
from unittest.mock import AsyncMock, patch

import numpy as np
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app_clock
import voice_service as service
from voice_queries import normalize_voice


class VoiceTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'tmp')
        self.addCleanup(tmp.cleanup)
        env=patch.dict(os.environ,FLOW_DATA=tmp.name,PYTHON_DOTENV_DISABLED='1',OPENAI_API_KEY='',
                       FLOW_MODE='demo',FLOW_CLOUD_DAILY_CALLS='0',FLOW_TEST_MEMORY='1')
        env.start()
        self.addCleanup(env.stop)
        app=FastAPI()
        app.include_router(service.router)
        self.client=TestClient(app)
        self.headers={'Content-Type':'application/octet-stream'}
        self.samples=(np.sin(np.arange(6400)*.135)*5000).astype('<i2').tobytes()

    def test_audio_limits_and_silence(self):
        for body in (b'',bytes(6000),bytes(3301),bytes(640001)):
            self.assertGreaterEqual(self.client.post('/api/voice/recognize',headers=self.headers,content=body).status_code,400)
        self.assertEqual(self.client.post('/api/voice/recognize',content=self.samples).status_code,415)

    def test_interim_local_only(self):
        with patch.object(service,'decode',return_value={'text':'partial','partial':True}) as decode:
            r=self.client.post('/api/voice/recognize?partial=true&language=kn',content=self.samples,headers=self.headers)
            self.assertTrue(r.json()['partial'])
            self.assertEqual(decode.call_args.args[1:],('kn',True))
        self.assertEqual(len(list(Path(os.environ['FLOW_DATA']).iterdir())),0)

    def test_consent_and_budget(self):
        with patch.object(service.openai_tools,'transcribe',return_value='test') as call:
            url='/api/voice/recognize?provider=cloud'
            def send(path=url):
                return self.client.post(path,content=self.samples,headers=self.headers)
            self.assertEqual(send().status_code,403)
            self.headers['x-flow-voice-consent']='yes'
            self.assertEqual(send().status_code,503)
            call.assert_not_called()
            with patch.dict(os.environ,OPENAI_API_KEY='fake',FLOW_CLOUD_DAILY_CALLS='1'):
                self.assertEqual(send(url+'&partial=true').status_code,422)
                self.assertEqual(send().json()['text'],'test')
                service.cloud_budget.reserve()
                self.assertEqual(send().status_code,503)
                self.assertEqual(call.call_count,1)

    @unittest.skipUnless(service.find_spec('websockets'), 'Optional WebSocket transport')
    def test_mock_realtime(self):
        class Connection:
            sent=None
            async def __aenter__(self):return self
            async def __aexit__(self,*args):return False
            async def send(self,packet):self.sent=json.loads(packet)
            async def recv(self):return json.dumps(next(self.events))
        connection=Connection()
        connection.events=iter([dict(type='response.output_audio.delta',delta=base64.b64encode(self.samples).decode()),
                                dict(type='response.done',response=dict(status='completed',usage=dict(total_tokens=31)))])
        with patch.dict(os.environ,OPENAI_API_KEY='fake',FLOW_CLOUD_DAILY_CALLS='1'),patch(
                'websockets.asyncio.client.connect',return_value=connection):
            result=asyncio.run(service.realtime_audio('A synthetic script.',AsyncMock(is_disconnected=AsyncMock(return_value=False))))
            self.assertEqual(result[:4],b'RIFF')
            self.assertEqual(connection.sent['type'],'response.create')
            self.assertIn('Budget exhausted',service.cloud_budget.status())

    def test_query_units_and_ids(self):
        state=dict(sites=[dict(id='RT-0123')])
        self.assertEqual(normalize_voice('RT one two three',state),'RT-0123')
        self.assertIn('1200',normalize_voice('twelve hundred square feet',state))
        self.assertIn('6:15 pm',normalize_voice('at quarter past six pm',state))
        self.assertEqual(normalize_voice('R T one two three',state),'RT-0123')
        self.assertEqual(normalize_voice('one point five crore',state),'1.5 crore')
        self.assertEqual(normalize_voice('thirty by forty',state),'30 by 40')
        self.assertEqual(normalize_voice('four thirty tomorrow',state),'4:30 tomorrow')
        self.assertEqual(normalize_voice('the day before yesterday',state),'2 days ago')
        state['sites'][0]['number']='891'
        self.assertEqual(normalize_voice('site number eight nine one',state),'RT-0123')
        state['sites'].append(dict(id='RT-123'))
        with self.assertRaises(ValueError):normalize_voice('RT one two three',state)

    @unittest.skipIf(os.getenv('FLOW_TEST_SKIP_MODELS') == '1', 'Model-backed conversation requires local weights')
    def test_scoped_conversation(self):
        import server
        from scripts.nlp_eval import fixture,NOW
        self.assertEqual(server.database,':memory:')
        self.addCleanup(server.save,server.state())
        old=list(server.db.execute('select * from photos'))
        def restore():
            with server.db:
                server.db.execute('delete from photos')
                server.db.executemany('insert into photos values(?,?,?)',old)
        self.addCleanup(restore)
        server.db.execute('delete from photos')
        fixture(server)
        token=app_clock.override.set(NOW.replace(tzinfo=app_clock.IST))
        self.addCleanup(app_clock.override.reset,token)
        ctx={'voice':True,'thread':uuid.uuid4().hex}
        def ask(q):return server.ask(dict(q=q,context=ctx))
        before=server.db.total_changes
        self.assertEqual(ask('Am I free tomorrow at quarter past two pm?')['kind'],'clarify')
        slots=ask('Find a free 45 minute slot tomorrow at quarter past two pm')['availability']
        self.assertEqual([slot['time'][11:16] for slot in slots],['14:15'])
        self.assertFalse(ask('Find a free 30 minute slot tomorrow at four pm')['availability'])
        group=ask('List all available sites')['sites']
        self.assertEqual(len(group),2)
        self.assertEqual(ask('Show the second one')['sites'],group[1:])
        self.assertFalse(ask('Who is interested in this site?')['clients'])
        self.assertEqual(ask('And the first property?')['sites'],group[:1])
        self.assertEqual(ask('Who is interested in it?')['clients'],['1'])
        self.assertEqual(ask('When is their next meeting?')['events'][0]['id'],'e3')
        self.assertTrue(ask('Compare both of them')['comparison'])
        self.assertIn(group[0],ask('Which one is larger?')['text'])
        self.assertEqual(ask('Show the fourth one')['kind'],'clarify')
        self.assertEqual(ask('Who is interested in it?')['kind'],'clarify')
        self.assertFalse(ask('What happened the day before yesterday?').get('events'))
        self.assertEqual(before,server.db.total_changes)

    def test_new_records_spoken_path(self):
        import server
        self.assertEqual(server.database,':memory:')
        self.addCleanup(server.save,server.state())
        token=app_clock.override.set(dt.datetime(2033,1,1,8,tzinfo=app_clock.IST))
        self.addCleanup(app_clock.override.reset,token)
        rand=random.Random(69315)
        for i in range(20):
            name=' '.join(''.join(rand.choices('bcdefghijkmnopqrstu',k=7)).title() for _ in range(2))
            key=str(rand.randrange(2000,9999))
            site='LX-'+key
            cid=uuid.uuid4().hex
            record=dict(crmVersion=1,calendarChanges=[],clients=[dict(name=name,id=cid,email='',phone='',notes='')],
                sites=[dict(id=site,number=key,name='Park',client=cid,status='Reserved',record=105,interests={cid:'Continue meeting'})],
                meetings=[dict(id=uuid.uuid4().hex,client=cid,site=site,time='2033-02-11T10:15',title='Visit')])
            server.save(record)
            ctx={'voice':True,'thread':uuid.uuid4().hex}
            def ask(q):return server.ask(dict(q=q,context=ctx))
            self.assertEqual(ask("Find properties in UnregisteredLayout")['kind'],'unavailable')
            self.assertIn(site,ask("Find plots near Park")['sites'])
            digits=' '.join('zero one two three four five six seven eight nine'.split()[int(n)] for n in key)
            self.assertEqual(ask('show LX '+digits).get('sites'),[site])
            query=rand.choice(['Next appointment with ','Umm when is my next meeting with '])+name
            a=ask(query)
            self.assertIn('2033-02-11T10:15',a['text'])
            record['meetings'][0].update(time=f'2033-03-{i+1:02d}T14:35')
            server.save(record)
            self.assertIn(record['meetings'][0]['time'],ask(query)['text'])
            self.assertTrue(ask('Client named Zivano Tetrin')['missingClient'])
            before=server.db.total_changes
            late=ask('Arrange a meeting with '+name+' tomorrow at half past five pm')
            self.assertEqual(late['kind'],'clarify')
            self.assertIn('working time',late['text'])
            preview=ask('Arrange a meeting with '+name+' tomorrow at half past three pm')
            self.assertEqual(preview['preview']['time'],'2033-01-02T15:30')
            self.assertTrue(ask('Cancel the proposed meeting')['cancelled'])
            self.assertFalse(ask('Confirm it twice').get('preview'))
            self.assertEqual(before,server.db.total_changes)
