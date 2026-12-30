"""Isolated integrity and semantic regression tests; external transports blocked."""
import os,tempfile,unittest,copy,sqlite3,json
from pathlib import Path
from unittest.mock import patch

_tmp=Path(os.getenv('FLOW_TEST_ARTIFACTS',str(Path(__file__).resolve().parents[1]/'tmp')))
_tmp.mkdir(exist_ok=True)
_sandbox=tempfile.TemporaryDirectory(prefix='flowfiles-tests-',dir=_tmp)
os.environ['FLOW_DATA']=str(Path(_sandbox.name)/'data')
os.environ['OPENAI_API_KEY']=''
os.environ['FLOW_MODE']='demo'
os.environ['FLOW_TEST_MEMORY']='1'
import requests
requests.sessions.Session.request=lambda *a,**kw:(_ for _ in ()).throw(RuntimeError('External transport disabled in tests'))
import server
from fastapi.testclient import TestClient
from contracts import validate_change

class Hardening(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.baseline=copy.deepcopy(server.state())
 def setUp(self):
  server.save(copy.deepcopy(self.baseline))
  with server.lock,server.db:
   server.db.execute('DELETE FROM upload_jobs')
   server.db.execute('DELETE FROM calendar_sync')
  async def local_app(scope,receive,send):
   if scope['type']=='http':scope={**scope,'client':('127.0.0.1',51000)}
   await server.app(scope,receive,send)
  self.client=TestClient(local_app,base_url='http://127.0.0.1',raise_server_exceptions=False)
 def query(self,q):return server.ask({'q':q})
 def test_invalid_record_references(self):
  s=server.get();site=s['sites'][0]
  for row,kind in [(dict(id='bad-time',client=s['clients'][0]['id'],site=site['id'],title='Visit',time='bad'),'meetings'),(dict(site,client='absent',status='Sold'),'sites')]:
   self.assertEqual(self.client.post('/api/change',json={'kind':kind,'row':row}).status_code,422)
 def test_stale_write_preserves_first_change(self):
  row=copy.deepcopy(server.get()['clients'][0]);stale=copy.deepcopy(row)
  row['phone']='updated'
  server.change(dict(kind='clients',row=row))
  stale['notes']='stale notes'
  self.assertEqual(self.client.post('/api/change',json=dict(kind='clients',row=stale)).status_code,409)
  self.assertEqual(server.state()['clients'][0]['phone'],'updated')
 def test_negated_and_union_statuses(self):
  s=server.get()
  self.assertEqual(set(self.query('list clients who are not confirmed')['clients']),{c['id'] for c in s['clients'] if c['stage']!='Confirmed'})
  self.assertEqual(set(self.query('list all plots except sold ones')['sites']),{t['id'] for t in s['sites'] if t['status']!='Sold'})
  self.assertEqual(set(self.query('list available or reserved plots')['sites']),{t['id'] for t in s['sites'] if t['status'] in ('Available','Reserved')})
 def test_multiple_properties(self):
  self.assertEqual(set(self.query('status of BDA-084 and BDA-085')['sites']),{'BDA-084','BDA-085'})
 def test_no_ownership_inference(self):
  self.assertEqual(self.query('who is the legal registered owner of BDA-084')['kind'],'unavailable')
 def test_incomplete_actions_and_ranges_clarify(self):
  for q in ('schedule a meeting with Priya Reddy','schedule a meeting with Priya Reddy tomorrow at 19 pm','calendar tomorrow and the day after tomorrow','meetings between 1 January and 3 January'):
   self.assertEqual(self.query(q)['kind'],'clarify',q)
 def test_unknown_jobs_and_invalid_shapes(self):
  self.assertEqual(self.client.get('/api/job/missing').status_code,404)
  self.assertEqual(self.client.post('/api/change',json={}).status_code,422)
 def test_loopback_only(self):
  self.assertEqual(self.client.get('/api/state',headers={'Host':'example.com'}).status_code,403)
 def test_failed_change_is_atomic(self):
  before=server.state()
  self.client.post('/api/change',json=dict(kind='clients',row={'id':'invalid','name':''}))
  self.assertEqual(server.state(),before)
 def test_confirmed_outcome(self):
  import meeting_plans as plans,calendar_conversation as chat
  thread='d'*32
  state=server.get()
  t=next(t for t in state['sites'] if t.get('client') and t['status']=='Reserved')
  row=dict(id='outcome-test',client=t['client'],site=t['id'],title='Visit',time='2001-06-05T10:00')
  server.change(dict(kind='meetings',row=row,conflictReviewed=True))
  raw=server.state()
  raw['meetings']=[e for e in raw['meetings'] if e['id']==row['id']]
  server.save(raw)
  result=chat.route('complete last meeting as confirmed',server.get(),plans.session(thread),True)
  decision=plans.Decision(thread=thread,token=result['preview']['token'],decision='confirm')
  self.assertFalse(server.state()['meetings'][0].get('completed'))
  plans.decide(decision)
  self.assertEqual(server.state()['meetings'][0]['outcome'],'Confirmed')
  with self.assertRaises(server.HTTPException):plans.decide(decision)
 def test_provider_scope(self):
  import calendar_api as cal
  from meeting_plans import principal
  token=principal.set('ownerA')
  self.addCleanup(principal.reset,token)
  state=server.get()
  row=dict(id='private-sync',client=state['clients'][0]['id'],site=state['sites'][0]['id'],title='Visit',time='2033-06-05T10:00')
  server.change(dict(kind='meetings',row=row,sync=True,conflictReviewed=True))
  operation=server.pending_sync()[0]
  remote=dict(row,id='external',googleId='xyz',title='Personal event')
  cal.refresh(cal.CalendarWindow(start='2033-06-01',until='2033-07-01',events=[remote]))
  with server.lock:
   second=principal.set('ownerB')
   try:
    self.assertEqual(server.pending_sync(),[])
    self.assertEqual(cal.sync_status()['pending'],0)
    self.assertIsNone(cal.calendar_events(server.get())[1])
    cal.disconnect()
    for fn in (lambda:server.acknowledge_sync(dict(id=operation['id'],googleId='xyz')),lambda:cal.sync_failure(cal.SyncFailure(id=operation['id'],error='test')),lambda:server.change(dict(kind='meetings',row=dict(row,revision=1),delete=True))):
     with self.assertRaises(server.HTTPException) as err:fn()
     self.assertIn(err.exception.status_code,(403,404))
   finally:principal.reset(second)
  self.assertIsNotNone(cal.calendar_events(server.get())[1])
  cal.disconnect()
 def test_calendar_operation_survives_local_save(self):
  e=dict(id='sync-test',client='0',site=server.get()['sites'][0]['id'],title='Visit',time='2027-01-03T12:00')
  server.change(dict(kind='meetings',row=e,sync=True))
  pending=server.pending_sync()
  self.assertTrue(any(x['row']['id']=='sync-test' for x in pending))
  self.assertTrue(any(x['id']=='sync-test' for x in server.state()['meetings']))
 @unittest.skipIf(os.getenv('FLOW_TEST_SKIP_MODELS')=='1','Model assets are intentionally excluded from Git')
 def test_batch_invariance(self):
  import language,numpy as np
  q='status of a client'
  np.testing.assert_allclose(language.encode([q])[0],language.encode([q,'a much longer question about calendar and clients'])[0],rtol=1e-6,atol=1e-6)
 def test_upload_is_durable_and_bounded(self):
  import jobs
  with patch.object(jobs.pool,'submit') as submit:
   key=jobs.submit(b'original-bytes',{'id':'audit-photo'})
   self.assertTrue((jobs.staging/(key+'.upload')).exists())
   self.assertEqual(jobs.status(key),'pending')
   self.assertEqual(jobs.submit(b'original-bytes',{'id':'audit-photo'}),key)
  self.assertEqual(self.client.get('/api/job/'+key).status_code,200)

 def test_invalid_types_and_readonly_fields(self):
  c=copy.deepcopy(server.get()['clients'][0]);c['phone']=['invalid']
  self.assertEqual(self.client.post('/api/change',json=dict(kind='clients',row=c)).status_code,422)
  e=copy.deepcopy(server.get()['meetings'][0]);e['googleId']='untrusted-id'
  self.assertEqual(self.client.post('/api/change',json=dict(kind='meetings',row=e)).status_code,422)

 def test_extra_constraints_are_not_discarded(self):
  for q in ('clients who are not confirmed and have a phone','list available or reserved plots in Kengeri','meetings last two weeks','calendar this year'):
   self.assertEqual(self.query(q)['kind'],'clarify',q)

 @unittest.skipIf(os.getenv('FLOW_TEST_SKIP_MODELS')=='1','Model-backed end-to-end draft check requires local weights')
 def test_timezone_clock_can_be_injected(self):
  import datetime as dt
  from app_clock import override,IST
  token=override.set(dt.datetime(2026,12,31,23,30,tzinfo=IST))
  try:
   a=self.query('schedule a meeting with Priya Reddy tomorrow at 4 pm')
   self.assertEqual(a['draft']['time'][:10],'2027-01-01')
  finally:override.reset(token)

 def test_upload_recovery_uses_retained_original(self):
  import jobs,time
  key='recovery-fixture';path=jobs.staging/(key+'.upload');path.write_bytes(b'retained')
  with server.lock,server.db:
   server.db.execute('INSERT OR REPLACE INTO upload_jobs VALUES(?,?,?,?,?,?)',(key,'recovery-photo','{}','running','',time.time()))
  with patch.object(jobs.pool,'submit') as submit:jobs.recover();self.assertTrue(submit.called)
  with patch.object(jobs.store,'process',return_value=True) as process:
   self.assertTrue(jobs.run(key));process.assert_called_once_with(b'retained',{})
  self.assertEqual(jobs.status(key),'indexed');self.assertFalse(path.exists())

 def test_production_oidc_signature_claims_and_write_scope(self):
  import jwt,datetime as dt
  from cryptography.hazmat.primitives.asymmetric import rsa
  from security import AccessMiddleware
  key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
  claims=dict(sub='test-user',iss='https://identity.example',aud='flowfiles',exp=dt.datetime.now(dt.timezone.utc)+dt.timedelta(minutes=5),scope='flowfiles:read')
  env=dict(FLOW_MODE='production',FLOW_OIDC_JWKS='https://identity.example/keys',FLOW_OIDC_ISSUER=claims['iss'],FLOW_OIDC_AUDIENCE=claims['aud'])
  # Rebuild the full FastAPI stack under the production fixture, then restore
  # the demo stack. Calling the router alone skips FastAPI's request context.
  with patch.dict(os.environ,env),patch.object(jwt,'PyJWKClient') as jwks,patch.object(server.app,'middleware_stack',None):
   jwks.return_value.get_signing_key_from_jwt.return_value.key=key.public_key()
   access=AccessMiddleware(server.app)
   token=jwt.encode(claims,key,algorithm='RS256')
   self.assertTrue(access.authenticate('Bearer '+token,False))
   self.assertFalse(access.authenticate('Bearer '+token,True))
   writer=jwt.encode({**claims,'scope':'flowfiles:read flowfiles:write'},key,algorithm='RS256')
   self.assertTrue(access.authenticate('Bearer '+writer,True))
   client=TestClient(server.app)
   a={'Authorization':'Bearer '+writer}
   b={'Authorization':'Bearer '+jwt.encode({**claims,'sub':'second-user','scope':'flowfiles:read flowfiles:write'},key,algorithm='RS256')}
   event=dict(id='oidc-private',time='2033-08-15T10:00',title='Personal fixture',googleId='personal',client='',site='',external=True)
   window={'from':'2033-08-01','until':'2033-09-01','events':[event]}
   self.assertEqual(client.post('/api/calendar/refresh',json=window,headers={'Authorization':'Bearer '+token}).status_code,403)
   self.assertEqual(client.post('/api/calendar/refresh',json=window,headers=a).status_code,200)
   self.assertNotIn('Personal fixture',client.get('/api/calendar/insights?day=2033-08-15',headers=b).text)
   client.post('/api/calendar/disconnect',json={},headers=b)
   self.assertIn('Personal fixture',client.get('/api/calendar/insights?day=2033-08-15',headers=a).text)
   client.post('/api/calendar/disconnect',json={},headers=a)
   invalid=jwt.encode({**claims,'aud':'wrong-audience'},key,algorithm='RS256')
   with self.assertRaises(jwt.InvalidAudienceError):access.authenticate('Bearer '+invalid,False)

 def test_cloud_disabled_without_an_explicit_limit(self):
  import cloud_budget
  with patch.dict(os.environ,OPENAI_API_KEY='test-placeholder',FLOW_CLOUD_DAILY_CALLS='0'):
   self.assertFalse(cloud_budget.configured())
   with self.assertRaises(RuntimeError):cloud_budget.reserve()

 def test_calendar_receipt_does_not_overwrite_a_newer_edit(self):
  e=dict(id='receipt-test',client='0',site=server.get()['sites'][0]['id'],title='Old title',time='2027-01-03T12:00')
  server.change(dict(kind='meetings',row=e,sync=True))
  op=next(x for x in server.pending_sync() if x['row']['id']==e['id'])
  current=next(x for x in server.get()['meetings'] if x['id']==e['id']);current['title']='New title'
  server.change(dict(kind='meetings',row=current))
  result=server.acknowledge_sync(dict(id=op['id'],googleId='ff'+e['id'].encode().hex()))
  self.assertEqual(next(x for x in result['meetings'] if x['id']==e['id'])['title'],'New title')

 def test_upload_queue_rejects_excess_work(self):
  import jobs,time
  from fastapi import HTTPException
  with server.lock,server.db:
   server.db.executemany('INSERT INTO upload_jobs VALUES(?,?,?,?,?,?)',[(str(i),'fixture-'+str(i),'{}','pending','',time.time()) for i in range(32)])
  with self.assertRaises(HTTPException) as raised:jobs.submit(b'fixture',{'id':'excess'})
  self.assertEqual(raised.exception.status_code,429)

 def test_backup_restore_checks_database_and_file_hashes(self):
  from scripts import maintenance
  fixture=Path(_sandbox.name)/'backup-source';fixture.mkdir()
  for folder in ('storage','test-data','models'):(fixture/folder).mkdir()
  (fixture/'test-data'/'fixture.bin').write_bytes(b'preservation fixture')
  for name in ('manifest.json','parcels.json'):(fixture/name).write_text('[]')
  with sqlite3.connect(fixture/'storage'/'flow.db') as db:
   db.execute('CREATE TABLE records(value TEXT)');db.execute("INSERT INTO records VALUES('preserved')")
  backup=Path(_sandbox.name)/'backup';restored=Path(_sandbox.name)/'restored'
  with patch.object(maintenance,'ROOT',fixture),patch.object(maintenance,'DATA',fixture/'storage'):
   maintenance.backup(backup);maintenance.restore(backup,restored)
  self.assertEqual((restored/'test-data'/'fixture.bin').read_bytes(),b'preservation fixture')
  with sqlite3.connect(restored/'storage'/'flow.db') as db:self.assertEqual(db.execute('SELECT value FROM records').fetchone()[0],'preserved')
  with self.assertRaises(ValueError):maintenance.restore(backup,restored)
  (backup/'test-data'/'fixture.bin').write_bytes(b'changed')
  with self.assertRaises(ValueError):maintenance.restore(backup,Path(_sandbox.name)/'bad-restore')

if __name__=='__main__':unittest.main()

class ReportIntegration(unittest.TestCase):
 def test_inventory_review_version(self):
  import business_api as b
  key=server.get()['sites'][0]['id']
  form=b.InventoryReview(id=key,revision=0,reviewed=True,features=['Trees'])
  b.review_inventory(form)
  try:
   with self.assertRaises(server.HTTPException) as err:b.review_inventory(form)
   self.assertEqual(err.exception.status_code,409)
   self.assertEqual(b.dashboard()['reviews'][key]['features'],['Trees'])
  finally:
   with server.db:server.db.execute('DELETE FROM inventory_reviews WHERE id=?',(key,))
 def test_privacy_and_trends(self):
  import business_api as b
  today=b.local_now().date()
  location=server.get()['sites'][0]['name']
  with self.assertRaises(server.HTTPException):b.record_request(b.RequestCount(location=location,tags=['personal note']))
  for tags in [list(b.FEATURES[:2]),list(reversed(b.FEATURES[:2]))]:
   b.record_request(b.RequestCount(location=location,tags=tags))
  r=b.dashboard(start=today,end=today,location=location)
  self.assertEqual(r['requests']['Features'][b.FEATURES[0]],2)
  self.assertEqual(len(r['demand']),1)
  self.assertFalse(b.dashboard(end=today-b.dt.timedelta(days=1))['demand'])
  self.assertIsNone(b.dashboard(start=today,end=today,location='missing')['comparison']['Dated sales']['growth'])
  with server.db:server.db.execute('DELETE FROM demand_counts')
 def test_reports(self):
  import business_api,io,openpyxl
  r=business_api.dashboard()
  self.assertEqual(len(r['inventory']),len(server.get()['sites']))
  b=openpyxl.load_workbook(io.BytesIO(business_api.dashboard(export='xlsx').body))
  self.assertEqual(b['inventory'].max_row,len(r['inventory'])+1)
  self.assertTrue(business_api.dashboard(export='pdf').body.startswith(b'%PDF'))
