"""Exercise the new assistant in a disposable database with a mocked remote transport."""
import os,sqlite3,tempfile,json,datetime as dt
from pathlib import Path
from unittest.mock import patch
from test_support import baseline,current_change
from PIL import Image
root=Path(tempfile.mkdtemp(dir='tmp'))
os.environ.update(FLOW_DATA=str(root),OPENAI_API_KEY='')
with sqlite3.connect(baseline().as_uri()+'?mode=ro',uri=True) as src, sqlite3.connect(root/'flow.db') as dest:src.backup(dest)
import server as app,openai_tools as ai,assistant_engine as engine,ledger
def change(body):return current_change(app,body)
def ask(q,**kwargs):return app.ask(dict(q=q,**kwargs))
today=dt.datetime.now(ledger.IST).date()
last=str(today-dt.timedelta(days=today.weekday()+2))
s=app.get()
original=s['projects']
q='how many projects did we complete last week'
baseline=len(ask(q).get('projects',[]))
item=app.project(dict(name='Test construction',completed=last))['projects'][0]
assert len(ask(q)['projects'])==baseline+1
app.project(dict(item,completed=None))
assert len(ask(q)['projects'])==baseline
assert app.activity(item['id'])[0]['before']['completed']==last
try:app.project(dict(name='Invalid',completed=str(today+dt.timedelta(days=1))))
except app.HTTPException as e:assert e.status_code==400
else:raise AssertionError
print('PASS dated projects, reopening, validation')
site=s['sites'][0]['id']
a,b=[c['id'] for c in s['clients'][:2]]
for buyer in (a,b):
 change(dict(kind='sites',row=dict(id=site,status='Sold',client=buyer)))
assert app.activity(site)[0]['before']['client']==a and app.activity(site)[0]['after']['client']==b
meeting=dict(id='test-visit',site=site,client=b,time=str(today)+'T10:00',title='Visit',notes='DO_NOT_STORE')
change(dict(kind='meetings',row=meeting.copy()))
meeting['time']=str(today)+'T11:00'
change(dict(kind='meetings',row=meeting.copy()))
for action in ('Rejected','Continue meeting','Confirmed'):
 change(dict(kind='meetings',row=meeting.copy(),complete=action))
rows=app.activity(meeting['id'])
assert [x['event'] for x in rows]==['Confirmed','Continue meeting','Rejected','Rescheduled','Created'],rows
assert 'DO_NOT_STORE' not in str(rows)
assert app.activity(site)[0]['event']=='Sale confirmed'
app.db.execute("INSERT INTO photos VALUES('test',?,?)",(json.dumps(dict(client=a,site=site)),'[]'))
assert app.activity('test')[0]['event']=='Uploaded'
app.db.rollback()
assert not app.activity('test')
print('PASS assignments, sales, rejections, calendar changes, photo rollback')
assert engine.verify({'kind':'records','text':'bad','clients':['invalid']},s)['kind']=='unavailable'
assert ask('when did we meet her',context=dict(id='missing'))['kind']=='clarify'
assert ask('which client is named Dhyan').get('missingClient')
event=dict(meeting,id='external',title='External check',time=str(today+dt.timedelta(days=1))+'T08:00',googleId='remote')
result=ask('calendar tomorrow',google={'from':str(today),'until':str(today+dt.timedelta(days=5)),'events':[event]})
assert any(e['id']=='external' for e in result['events']) and 'Google Calendar' in result['source']
print('PASS stale context, absent names, invalid IDs and simulated Google event')
def mock_call(post,tool,**args):
 post.return_value.json.return_value=dict(status='completed',output=[dict(type='function_call',name=tool,arguments=json.dumps(args))])
with patch.dict(os.environ,OPENAI_API_KEY='fake',FLOW_CLOUD_DAILY_CALLS='32'),patch.object(ai.requests,'post') as post:
 user=s['clients'][0]['name']
 query='status of '+user
 plain=ask(query)
 assert not post.called
 mock_call(post,'clients',name=user,operation='status')
 opts=dict(language=True)
 assert ask(query,cloud=opts)['engine'].startswith('OpenAI')
 payload=post.call_args.kwargs['json']
 assert not payload['store'] and all(t['strict'] for t in payload['tools'])
 mock_call(post,'clients',name=s['clients'][1]['name'],operation='status')
 assert ask(query,cloud=opts)['text']==plain['text']
 post.side_effect=TimeoutError()
 assert ask(query,cloud=opts)['engine']=='Local'
 post.side_effect=None
 items=s['photos'][:2]
 for m in items:Image.new('RGB',(10,10),'blue').save(root/m['id'],'JPEG')
 def rank(*args,**kw):return [dict(id=m['id'],score=.56) for m in items]
 mock_call(post,'matches',indices=[2])
 result=engine.run('show me a plot with a blue gate',s,rank,{},dict(vision=True),root)
 assert result['photos'][0]['id']==items[1]['id'] and len(result['photos'])==1,result
 mock_call(post,'matches',indices=[3])
 assert 'warning' in engine.run('show me a plot with a blue gate',s,rank,{},dict(vision=True),root)
 post.return_value.json.return_value={'text':'test'}
 assert ai.transcribe(b'audio','webm')=='test'
 post.return_value.content=b'RIFFaudio'
 assert app.speak(dict(text='test',cloud=True)).body==b'RIFFaudio'
 print('PASS opt-in, strict tools, literal names, timeout fallback, visual IDs and audio transport (mocked)')

# Separately written probes, outside the generated scenario templates.
from questions import period
assert period('last monday',today)[0]<today
assert period('last weekend',today)[1]<=today
for wording in ('pull up b d a oh eight three','where is BDA number zero eight three','give me B D A 0 8 3 please'):
 assert ask(wording).get('sites')==['BDA-083'],wording
assert ask('read out photo number one zero zero')['photos'][0]['id']==next(p['id'] for p in s['photos'] if p['site']=='PHOTO-100')
assert ask('who was our most recently confirmed client')['clients']==[b]
assert ask('do we have any projects completed since January')['kind']=='clarify'
assert not ask('calendar updates yesterday',google={'from':str(today),'until':str(today+dt.timedelta(days=5)),'events':[dict(event,updated=today.isoformat()+'T09:00:00Z')]}).get('changes')
assert ask('could you tell me the status of the client called Rohan Unknown please')['missingClient']
print('PASS spoken identifiers, relative dates, confirmed client, remote update window and unknown person')
