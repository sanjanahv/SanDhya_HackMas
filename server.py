import openai_tools
from app_clock import local_now
from dotenv import load_dotenv
load_dotenv()
from store import *
from fastapi import FastAPI,UploadFile,Form,HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from relationships import decide,stage
import re,requests,concurrent.futures,uuid,numpy as np
import vision
app=FastAPI()
import calendar_api
from calendar_api import owner
calendar_api.install()
app.include_router(calendar_api.router)
import business_api
app.include_router(business_api.router)
import client_management
client_management.install()
app.include_router(client_management.router)
import geo_api,geo_store,geo_core
app.include_router(geo_api.router)
from security import AccessMiddleware
app.add_middleware(AccessMiddleware)
app.add_middleware(CORSMiddleware,allow_origins=['https://localhost','capacitor://localhost'],allow_methods=['GET','POST'],allow_headers=['Content-Type','X-Flow-Voice-Consent'])
import jobs
pool,tasks=jobs.pool,jobs.tasks
with lock,db:
 db.execute('CREATE TABLE IF NOT EXISTS calendar_sync(id TEXT PRIMARY KEY, payload TEXT, status TEXT, created TEXT)')
@app.on_event('startup')
def recover_uploads():jobs.recover()
@app.get('/api/state')
def get():
 s=state()
 for group in ('clients','sites','meetings'):
  for row in s[group]:row.setdefault('revision',0)
 for e in s['meetings']:
  if (e.get('googleId') or e.get('syncStatus')) and not calendar_api.owns(e['id']):
   for field in ('googleId','calendarId','updated','link','remoteStatus','lastSyncedAt','recurringEventId'):e.pop(field,None)
   e['syncStatus']='Managed by another user'
 for c in s['clients']:c['stage']=stage(s,c['id'])
 with lock:
  metadata=[with_features(json.loads(x)) for x, in db.execute("select json_remove(meta,'$.regions') from photos order by rowid desc")]
  geo_store.decorate(db,s['sites'],metadata)
 with lock:s.update(projects=ledger.records(db),assistantVersion=6,cloudReady=openai_tools.ready(),cloudStatus=openai_tools.cloud_budget.status(),deploymentMode=os.getenv('FLOW_MODE','demo'))
 return dict(**s,photos=metadata,google=os.getenv('GOOGLE_CLIENT_ID',''),maps=os.getenv('GOOGLE_MAPS_BROWSER_KEY',''))
@app.post('/api/change')
def change(body:dict):
 with lock:
   db.execute('BEGIN IMMEDIATE')
   try:
    return _change(body)
   except Exception:
    db.rollback()
    raise

def _change(body):
  s=state()
  from contracts import validate_change
  if body.get('kind')=='sites' and isinstance(body.get('row'),dict):
   row=body['row'].copy()
   row.pop('geo',None)
   current=next((t.copy() for t in s['sites'] if t['id']==row.get('id')),None)
   if current:
    geo_store.decorate(db,[current],[])
    for k in ('lat','lon'):
     if k in row and row[k]==current.get(k):row.pop(k)
   body=dict(body,row=row)
  original,merged=validate_change(body,s)
  if body['kind']=='meetings' and original and (original.get('googleId') or original.get('syncStatus')) and not calendar_api.owns(original['id']):
   raise HTTPException(403,'Only the linked calendar owner can modify this appointment.')
  kind=body['kind']
  r=merged.copy()
  if kind not in ('clients','sites','meetings'):raise HTTPException(400,'Unknown record')
  a=s[kind]
  r.pop('stage',None)
  before=next((x.copy() for x in a if x['id']==r['id']),None)
  if kind=='meetings' and not body.get('delete') and not r.get('completed') and (not before or any(before.get(k)!=r.get(k) for k in ('time','end'))):
   import calendar_service
   events,_=calendar_api.calendar_events(s)
   span=calendar_service.interval(r)
   p=calendar_api.policy()
   if (calendar_service.conflicts(events,*span,skip=r['id'],buffer=p['buffer']) or calendar_service.outside_policy(span,p)) and not body.get('conflictReviewed'):
    raise HTTPException(409,'This time overlaps a recorded appointment. Review the calendar and confirm the conflict explicitly.')
  if kind=='meetings':
   target=next((t for t in s['sites'] if t['id']==r.get('site')),None)
   if not target or not any(c['id']==r.get('client') for c in s['clients']):raise HTTPException(400,'Choose a site and client')
   if not body.get('delete'):ensure_link(target,r['client'])
  if kind=='meetings' and not body.get('delete') and body.get('complete'):
   r.pop('choosing',None)
   outcome=body['complete']
   values={'Continue meeting':'Reserved','Confirmed':'Sold','Rejected':'Available'}
   site=next((t for t in s['sites'] if t['id']==r.get('site')),None)
   if not site or not any(c['id']==r.get('client') for c in s['clients']) or outcome not in values:raise HTTPException(400,'Select a valid property, client and outcome')
   if site['client'] and site['client']!=r['client'] and outcome!='Rejected' and not body.get('reassign'):raise HTTPException(409,'Review the current site client before changing the assignment.')
   newly_sold=site['status']!='Sold' or site['client']!=r['client']
   decide(site,r['client'],outcome)
   if site['status']!='Sold':site.pop('soldAt',None)
   elif newly_sold and outcome=='Confirmed':site['soldAt']=local_now().isoformat(timespec='seconds')
   r.update(outcome=outcome,completed=local_now().isoformat(timespec='seconds'))
  if kind=='sites':
   original=next(t for t in s['sites'] if t['id']==r['id'])
   if r['status'] not in ('Available','Reserved','Sold'):raise HTTPException(400,'Invalid status')
   primary=r.get('client','') if r['status']!='Available' else ''
   if r['status']!='Available' and not primary:raise HTTPException(400,'Select the main client')
   links=r.get('interests',original['interests']).copy()
   for k in list(links):
    if links[k] in ('Confirmed','Continue meeting') and k!=primary:links[k]='Closed'
   r={**original,'status':r['status'],'client':primary,'interests':links}
   if primary:decide(r,primary,'Confirmed' if r['status']=='Sold' else 'Continue meeting')
   if r['status']!='Sold':
    # update() merges the record below, so clear any previous sale timestamp.
    r['soldAt']=None
   elif original['status']!='Sold' or original['client']!=primary:r['soldAt']=local_now().isoformat(timespec='seconds')
   if not links:raise HTTPException(400,'Keep a client or enquiry linked to this plot')
  if kind=='sites' and r['status']=='Available':r['client']=''
  if kind=='clients' and not r.get('name','').strip():raise HTTPException(400,'Enter a client name')
  if kind=='clients' and r.get('site'):
   site_id=r.pop('site'); t=next(t for t in s['sites'] if t['id']==site_id)
   if t['status']=='Available':decide(t,r['id'],'Continue meeting')
   else:ensure_link(t,r['id'])
  if body.get('delete'):
   if kind!='meetings':raise HTTPException(400)
   a[:]=[x for x in a if x['id']!=r['id']]
  else:
   old=next((x for x in a if x['id']==r['id']),None)
   if old:old.update(r)
   else:a.append(r)
  if kind=='meetings':
   action='Deleted' if body.get('delete') else 'Completed' if body.get('complete') else 'Created' if not before else 'Rescheduled' if before['time']!=r['time'] else 'Updated'
   s['calendarChanges'].insert(0,dict(action=action,at=local_now().isoformat(timespec='seconds'),title=r['title'],time=r['time'],previous=before['time'] if before else '',client=r['client'],site=r['site'],id=r['id']))
   s['calendarChanges']=s['calendarChanges'][:500]
  if not body.get('delete'):
   current=next(x for x in a if x['id']==r['id'])
   current['revision']=(original or {}).get('revision',0)+1
  if kind=='meetings' and body.get('sync'):
   r['calendarId']=(before or {}).get('calendarId') or ('primary' if (before or {}).get('googleId') else body.get('syncCalendar','primary'))
   if not body.get('delete'):current.update(syncStatus='Pending',calendarId=r['calendarId'])
   db.execute('INSERT OR IGNORE INTO calendar_owners VALUES(?,?)',(r['id'],owner()))
   if not calendar_api.owns(r['id']):raise HTTPException(403,'This calendar mapping belongs to another user.')
   payload=dict(row=r,remove=body.get('delete',False))
   db.execute('INSERT INTO calendar_sync(id,payload,status,created,owner) VALUES(?,?,?,?,?)',(uuid.uuid4().hex,json.dumps(payload),'pending',dt.datetime.now(ledger.IST).isoformat(),owner()))
  save(s)
  return get()

@app.get('/api/calendar-sync')
def pending_sync():
 with lock:
  return [dict(id=k,**json.loads(payload)) for k,payload in db.execute("SELECT id,payload FROM calendar_sync WHERE status='pending' AND owner=? ORDER BY created LIMIT 50",(owner(),))]

@app.post('/api/calendar-sync')
def acknowledge_sync(body:dict):
 if (set(body)-{'id','googleId','updated'} or not {'id','googleId'}<=set(body)) or not isinstance(body['id'],str) or not isinstance(body['googleId'],str):raise HTTPException(422,'Invalid sync receipt')
 with lock,db:
  row=db.execute("SELECT payload FROM calendar_sync WHERE id=? AND status='pending' AND owner=?",(body['id'],owner())).fetchone()
  if not row:raise HTTPException(404,'Sync operation not found')
  payload=json.loads(row[0]);s=state()
  expected=payload['row'].get('googleId') or ('ff'+payload['row']['id'].encode().hex())
  if not payload['remove'] and body['googleId']!=expected:raise HTTPException(422,'Unexpected remote event ID')
  event=next((e for e in s['meetings'] if e['id']==payload['row']['id']),None)
  if event and not payload['remove']:
   remaining=[json.loads(p) for k,p in db.execute("SELECT id,payload FROM calendar_sync WHERE status='pending' AND id!=? AND owner=?",(body['id'],owner()))]
   newer=any(p['row']['id']==event['id'] for p in remaining)
   event['calendarId']=payload['row'].get('calendarId','primary');event['lastSyncedAt']=local_now().isoformat(timespec='seconds')
   if isinstance(body.get('updated'),str):event['updated']=body['updated']
   event['googleId']=body['googleId'];event['syncStatus']='Pending' if newer else 'Synchronized';event['revision']=event.get('revision',0)+1
   for pending_id,pending_payload in db.execute("SELECT id,payload FROM calendar_sync WHERE status='pending' AND id!=? AND owner=?",(body['id'],owner())).fetchall():
    pending=json.loads(pending_payload)
    if pending['row']['id']==event['id']:
     pending['row'].update(googleId=body['googleId'],calendarId=event['calendarId'],updated=event.get('updated'))
     db.execute('UPDATE calendar_sync SET payload=? WHERE id=?',(json.dumps(pending),pending_id))
   db.execute('update state set content=?',(json.dumps(s),))
  db.execute("UPDATE calendar_sync SET status='done' WHERE id=?",(body['id'],))
 return get()
@app.get('/api/media/{key}')
def media(key:str):
 if not re.fullmatch('[a-f0-9]{64}(-sm)?([.]jpg)?',key) or not (root/key).exists():raise HTTPException(404)
 return FileResponse(root/key,media_type='image/jpeg' if key.endswith('.jpg') else Image.MIME.get(Image.open(root/key).format,'application/octet-stream'))
@app.get('/api/address')
def address(lat:float,lon:float):
 # Do not transmit private coordinates or infer a street address from a district.
 return ''
def match(m):
 x,y=m.get('lat'),m.get('lon')
 if x is None or y is None:return ''
 a=m.get('accuracy')
 if a is None or not 0<a<=12:return ''
 from shapely.geometry import Polygon,Point
 import math
 scale=111320*math.cos(math.radians(x))
 def shape(t):return Polygon([((lon-y)*scale,(lat-x)*110574) for lat,lon in t['polygon']])
 uncertainty=Point(0,0).buffer(a)
 sites=[t['id'] for t in state()['sites'] if abs(t['area']/float(t['record'])-1)<=.1 and shape(t).contains(uncertainty)]
 return sites[0] if len(sites)==1 else ''
@app.post('/api/check')
def check(file:UploadFile,info:str=Form('{}')):
 try:
  raw=file.file.read(30000001)
  if len(raw)>30000000:raise ValueError('30 MB maximum')
  m=geo_core.combine(inspect(raw),json.loads(info),geo_api.dataset()[0])
  with lock:m['duplicate']=bool(db.execute('select 1 from photos where id=?',(m['id'],)).fetchone())
  return m
 except Exception as e:raise HTTPException(400,'Check image format or size. '+str(e))
@app.post('/api/add')
def add(file:UploadFile,info:str=Form()):
 raw=file.file.read(30000001)
 try:
  m=json.loads(info)
  checked=geo_core.combine(inspect(raw),m,geo_api.dataset()[0])
  if checked['evidence']['issues'] and m.get('ack') is not True:raise ValueError()
  m={k:v for k,v in m.items() if k in ('id','site','client','notes','address','landmark') and isinstance(v,str)}
  m.update({k:v for k,v in checked.items() if k not in ('id','site')})
  if not isinstance(m,dict) or not all(k in m for k in ('id','site','client')):raise ValueError()
 except Exception:raise HTTPException(422,'Invalid image or metadata')
 if len(raw)>30000000 or hashlib.sha256(raw).hexdigest()!=m['id']:raise HTTPException(400,'File changed')
 t=next((t for t in state()['sites'] if t['id']==m['site']),None)
 if not any(c['id']==m.get('client') for c in state()['clients']):raise HTTPException(400,'Choose a client first')
 if not t and m['site']!='pending':raise HTTPException(400,'Select a site')
 if not t:
  m['site']='Pending-'+m['id'][:7]
 else:m.update(manual=True,linkedAt=dt.datetime.now(dt.timezone.utc).isoformat())
 if not m.get('address','').strip():
  from geo_areas import upload_label
  if m['evidence'].get('locationMode')=='upload':
   m['address']=upload_label(m['evidence']['device'])
  elif m['evidence'].get('manual'):m['address']='Manual location'
  elif m['evidence'].get('capture'):m['address']='Photo location'
  else:m['address']='Location unverified'
 return jobs.submit(raw,m)
@app.get('/api/job/{key}')
def job(key:str,detail:bool=False):
 status=jobs.status(key)
 return dict(status=status,step=jobs.steps.get(key,status)) if detail else status
@app.post('/api/job/{key}/retry')
def retry_job(key:str):return jobs.retry(key)
@app.post('/api/landmark')
def landmark(body:dict):
 label=body.get('landmark')
 if not isinstance(label,str) or len(label)>160:raise HTTPException(400,'Use up to 160 characters')
 with lock,db:
  row=db.execute('select meta from photos where id=?',(body.get('id'),)).fetchone()
  if not row:raise HTTPException(404,'Photo no longer available')
  m=json.loads(row[0])
  if m.get('ref'):raise HTTPException(400,'Listing references are read-only')
  m['landmark']=label.strip()
  db.execute('update photos set meta=? where id=?',(json.dumps(m),m['id']))
 return get()
@app.post('/api/link')
def link(body:dict):
 if body.get('verified') is not True:raise HTTPException(422,'Confirm the selected site')
 geo_api.review(dict(kind='photo',action='link',id=body.get('id'),site=body.get('site'),revision=body.get('revision',0),
                     status='confirmed',confirm=True,ack=body.get('ack',False)))
 return get()
@app.get('/api/search')
def search(q:str):
 return rank_photos(q)
def landmark_words(q):
 for pattern,word in [(r'j ?c ?b|backhoe|digger|earth ?mover','excavator'),(r'kerbs?|kerbstones?','curb'),(r'stairs|steps','staircase'),(r'overhead cables|power lines','overhead wires'),(r'skyscrapers?|high[- ]rise buildings?','high rise'),(r'autos?|tuk tuk','rickshaw'),(r'motorbike|moped|two wheeler','scooter'),(r'palm trees?','palms'),(r'grey','gray')]:
  q=re.sub(r'\b(?:'+pattern+r')\b',word,q)
 return q

def landmark_score(term,note):
 def tokens(x):
  return {w.removesuffix('s') for w in re.findall('[a-z0-9]+',landmark_words(x.lower())) if w not in 'a an of near by in on beside next with behind the under between and'.split()}
 wanted=tokens(term)
 shared=wanted & tokens(note)
 if not shared:return 0.
 weak={'white','black','red','blue','green','yellow','building','tree','house','road','large','tall','small'}
 return (.025 if shared<=weak else .085)*len(shared)/len(wanted)

def rank_photos(q,allowed=None,use_notes=True,all_scores=False,legacy=False):
 s=state()
 q=q.lower().strip()
 photos=[(m,v) for m,v in rows() if allowed is None or m['id'] in allowed]
 if any(m.get('indexVersion') not in (None,vision.INDEX_VERSION) for m,v in photos):raise HTTPException(409,'Photo index version differs. Preserve the current database and reindex on a copy.')
 sites={t['id']:t for t in s['sites']}
 for m,v in photos:
  sites.setdefault(m['site'],dict(id=m['site'],status='Unverified',client='',name=m['address']))
 for locality in sorted({m.get('area','').lower() for m,_ in photos if isinstance(m.get('area'),str)},key=len,reverse=True):
  if locality and re.search(r'\b'+re.escape(locality)+r'\b',q):
   photos=[(m,v) for m,v in photos if locality in m['address'].lower()]
   q=q.replace(locality,'')
   break
 for area in ['sir m visvesvaraya layout','sir m vishveswaraya layout','smv layout','kengeri','anjanapura','banashankari','dodda basti']:
  if area in q:
   def loc(name):
    return any(k in name.lower() for k in ['visvesvaraya','vishveswaraya','smv layout']) if area.startswith(('sir','smv')) else area in name.lower()
   photos=[(m,v) for m,v in photos if loc(m['address']) or any(loc(sites[k]['name']) for k in (m.get('sites') or [m['site']]))]
   q=q.replace(area,'')
 def keep(fn):
  nonlocal photos
  photos=[(m,v) for m,v in photos if any(fn(m,sites[k]) for k in (m.get('sites') or [m['site']]))]
 if re.search(r'(?:latest|most recent|last) (?:meeting|visit)',q):
  past=[e for e in s['meetings'] if e.get('completed') or e['time']<=local_now().isoformat()]
  if not past:return []
  last=max(past,key=lambda e:e.get('completed',e['time']))
  keep(lambda m,t:t['id']==last['site'] or (not last['site'] and t['client']==last['client']))
  q=re.sub(r'latest|most recent|last|meeting|visit|my',' ',q)
 for pattern,status in [(r'unsold|not sold',['Reserved','Available']),('unassigned|available|unoccupied',['Available']),('reserved|prospective|occupied',['Reserved']),('sold',['Sold'])]:
  if re.search(r'\b('+pattern+r')\b',q):
   keep(lambda m,t:t['status'] in status)
   q=re.sub(pattern,' ',q)
   break
 for c in sorted(s['clients'],key=lambda c:c['name'].lower() not in q):
  name=c['name'].lower()
  if any(len(w)>2 and re.search(r'\b'+re.escape(w)+r'\b',q) for w in name.split()):
   keep(lambda m,t:c['id'] in t.get('interests',{}) or c['id'] in m.get('referenceClients',[]) or m.get('client')==c['id'])
   for w in name.split():q=re.sub(r'\b'+re.escape(w)+r'\b',' ',q)
   break
 for site in sites.values():
  for key in [site['id'].lower(),site['name'].lower()]:
   if key and key in q:
    keep(lambda m,t:t['id']==site['id'])
    q=q.replace(key,' ')
 for word in ['bengaluru','nagarbhavi','bangalore']:
  if word in q:
   keep(lambda m,t:m.get('lat') is not None and ((abs(m['lat']-12.97)<.03 and abs(m['lon']-77.513)<.03) if word=='nagarbhavi' else (12.65<m['lat']<13.4 and 77.25<m['lon']<77.95)))
   q=q.replace(word,'')
 if not photos:return []
 if not legacy and os.getenv('FLOW_VISUAL_V3','1')=='1':
  from visual_search import rank
  try:ranked=rank(q,photos,use_notes)
  except ValueError as e:raise HTTPException(422,'Check the visual query or index shape') from e
  if all_scores or not ranked or ranked[0]['score'] is None:return ranked
  return ranked[:12]
 q=re.sub(r"\b(show|find|me|who|whose|which|was|is|client|associated|with|plots?|images?|one|beside|linked|to|remember|recall|seeing|there|where|had|seen|could|look|up|pull|showing|shows|featuring|vacant|land|lot|by|can|you|i|saw|landmarks?|the|site[s]?|property|properties|all|that|has|containing|contains|photos?|photographs?|pictures?|of|a|an|in|near|for|my|please|having|next to)\b|'s|[?.!]"," ",q)
 # Keep paired colours together when they describe a shared object.
 hue='black|white|red|orange|blue|green|yellow|brown|gray|grey|pink|purple'
 q=re.sub(r'\b('+hue+r')\s+and\s+(?=(?:'+hue+r')\s+\w+)',r'\1 ',q)
 terms=[landmark_words(' '.join(x.split())) for x in re.split(r'\band\b|,',q) if x.strip()]
 if not photos:return []
 if not terms:return [dict(id=m['id'],score=None) for m,v in photos]
 terms=terms[:6]
 scores=vision.similarity(photos,terms)
 image_scores=scores.copy()
 # Preserve the complete relationship as well as its separate components.
 joint=vision.similarity(photos,[' and '.join(terms)])[:,0] if len(terms)>1 else None
 for i,(m,v) in enumerate(photos):
  for j,t in enumerate(terms):
   if re.search(r'\b(road|street|lane)\b',t):scores[i,j]+=.016*(vision.road_score(v)-.5)
   if any(w in t.split() for w in m['objects']):scores[i,j]+=.018
   if use_notes and m.get('landmark'):scores[i,j]+=landmark_score(t,m['landmark'])
 rank=.55*scores.min(1)+.45*scores.mean(1)
 if joint is not None:rank=.75*rank+.25*joint
 return [dict(id=photos[i][0]['id'],score=round(float(rank[i]),3),accepted=False,evidence=dict(image=round(float(image_scores[i].mean()),3),manualNotes=bool(use_notes and photos[i][0].get('landmark')),relationshipVerified=False),indexVersion=photos[i][0].get('indexVersion','legacy')) for i in np.argsort(-rank)[:None if all_scores else 12] if all_scores or rank[i]>=max(rank)-.045]
from questions import answer
from speech import speak as local_speak
from voice_service import router as voice_router
app.include_router(voice_router)
import assistant_engine,openai_tools
from fastapi.responses import Response

@app.post('/api/speak')
def speak(body:dict):
 if body.get("cloud") is True and openai_tools.ready():
  try:return Response(openai_tools.speech(str(body.get("text",""))),media_type="audio/wav",headers={"Cache-Control":"no-store"})
  except Exception:pass
 return local_speak(body)

@app.post('/api/transcribe')
def transcribe(file:UploadFile):
 if not openai_tools.ready():raise HTTPException(503,"Cloud speech isn't configured")
 data=file.file.read(8000001)
 ext=(file.filename or "").split(".")[-1]
 if ext not in ("webm","mp4","ogg","wav") or not 0<len(data)<=8000000:raise HTTPException(400,"Check audio type or size")
 try:return dict(text=openai_tools.transcribe(data,ext))
 except Exception:raise HTTPException(503,"Speech recognition unavailable. Type your question or switch to browser voice.")

@app.get('/api/history')
def activity(record:str=''):
 with lock:return ledger.history(db,record)

@app.post('/api/project')
def project(body:dict):
 if set(body)-{'id','name','completed'} or not isinstance(body.get('name'),str) or (body.get('id') is not None and not isinstance(body['id'],str)):raise HTTPException(422,'Invalid project record')
 name=str(body.get('name','')).strip()
 when=body.get('completed') or None
 if not 1<=len(name)<=100:raise HTTPException(400,'Provide a project name')
 if when:
  try:day=dt.date.fromisoformat(when)
  except (TypeError,ValueError):raise HTTPException(400,'Invalid completion date')
  if day>dt.datetime.now(ledger.IST).date():raise HTTPException(400,'Completion cannot be in the future')
  when=day.isoformat()
 with lock,db:
  if body.get('id'):
   n=db.execute("UPDATE projects SET name=?,completed=? WHERE id=?",(name,when,body['id'])).rowcount
   if not n:raise HTTPException(404,'Project not found')
  else:
   db.execute('INSERT INTO projects VALUES(?,?,?,?)',(uuid.uuid4().hex,name,when,dt.datetime.now(ledger.IST).isoformat()))
 return get()

import dialogue,meeting_plans

@app.post('/api/decision')
def decision(body:meeting_plans.Decision):
 return meeting_plans.decide(body)

@app.post('/api/forget')
def forget(body:dict):
 meeting_plans.session(body.get('thread'),clear=True)
 return {'cleared':True}

@app.post('/api/ask')
def ask(body:dict):
 if set(body)-{'q','google','context','cloud'} or not isinstance(body.get('q'),str) or len(body['q'])>450:raise HTTPException(422,'Use a question of at most 450 characters')
 if not isinstance(body.get('context') or {},dict) or not isinstance(body.get('cloud') or {},dict):raise HTTPException(422,'Invalid question options')
 if any(k not in ('language','vision','voice') or type(v) is not bool for k,v in (body.get('cloud') or {}).items()):raise HTTPException(422,'Invalid cloud options')
 query=body['q'].strip()
 if not query:raise HTTPException(400,'Enter a question')
 s=get()
 google=body.get('google')
 if google:
  try:
   if not isinstance(google,dict) or (set(google)-{'from','until','events','calendarId'} or not {'from','until','events'}<=set(google)) or not isinstance(google['events'],list) or len(google['events'])>2000:raise ValueError()
   start,end=dt.date.fromisoformat(google['from']),dt.date.fromisoformat(google['until'])
   if not 0<(end-start).days<=736:raise ValueError()
   ids=set()
   for event in google['events']:
    if not isinstance(event,dict) or not all(isinstance(event.get(k),str) for k in ('id','time','title','client','site')):raise ValueError()
    if len(event['id'])>256 or len(event['title'])>500 or event['id'] in ids:raise ValueError()
    ids.add(event['id']);dt.datetime.fromisoformat(event['time'])
    if event['client'] and not any(c['id']==event['client'] for c in s['clients']):raise ValueError()
    if event['site'] and not any(t['id']==event['site'] for t in s['sites']):raise ValueError()
  except (ValueError,TypeError,KeyError):raise HTTPException(422,'Invalid browser calendar window')
  # De-duplicate synced events, including ones moved or removed remotely.
  s['meetings']=[e for e in s['meetings'] if not e.get('googleId') or e.get('calendarId','primary')!=google.get('calendarId','primary') or (not google['from']<=e['time'][:10]<=google['until'] and not any(g.get('googleId')==e['googleId'] for g in google['events']))]+google['events']
  s['googleLive']=True
 ctx=body.get('context') or {}
 if type(ctx.get('voice',False)) is not bool or ctx.get('responseLanguage','auto') not in ('auto','en','kn','hi'):raise HTTPException(422,'Invalid voice settings')
 if any(k in ctx and not isinstance(ctx[k],str) for k in ('id','site','photo','thread')):raise HTTPException(422,'Invalid reference')
 if 'visualIds' in ctx and (not isinstance(ctx['visualIds'],list) or len(ctx['visualIds'])>100 or any(not isinstance(x,str) for x in ctx['visualIds'])):raise HTTPException(422,'Invalid photo references')
 if re.search(r'\b(?:reserv\w*|histor\w*|previously)\b',query,re.I):
  with lock:
   s['activity']=[dict(kind=k,id=i,at=a,before=json.loads(b or '{}'),after=json.loads(v or '{}')) for k,i,a,b,v in db.execute('SELECT kind,record_id,at,before_json,after_json FROM activity ORDER BY seq DESC LIMIT 500')]
 from inventory_queries import has,PREFERENCE
 if has(query.casefold(),PREFERENCE):
  with lock:
   s['preferences']={k:json.loads(value) for k,value in db.execute('SELECT id,payload FROM client_preferences')}
   s['reviews']={k:json.loads(value) for k,value in db.execute('SELECT id,payload FROM inventory_reviews')}
 result=dialogue.run(query,s,rank_photos,ctx,body.get('cloud') or {},root)
 result['cloudStatus']=openai_tools.cloud_budget.status()
 result['query']=query
 result['lookupVersion']=4
 if not result.get('structured') and result['kind']=='records' and len(result.get('clients',[]))==1 and result.get('sites'):
  cid=result['clients'][0]
  upcoming=sorted([e for e in s['meetings'] if e['client']==cid and not e.get('completed') and e['time']>=local_now().isoformat()],key=lambda e:e['time'])
  result['hasCalendar']=True
  result['events']=[dict(e,phase='Next appointment') for e in upcoming[:1]]
  from questions import fmt
  result['text']+=(' Next meeting on '+fmt(upcoming[0])+'.' if upcoming else ' No upcoming meeting recorded.')
 if result['kind']=='calendar' or result.get('hasCalendar'):
  result['source']='Google Calendar browser relay + FlowFiles' if google else 'FlowFiles calendar'
  if google:result['calendarProvenance']='Browser-supplied calendar window; not independently fetched by this server'
 elif result['kind']=='changes':result['source']='Google Calendar browser relay + FlowFiles history' if google else 'FlowFiles change history'
 else:result['source']='FlowFiles'
 if result.get('projects') is not None:result['source']='FlowFiles projects'
 return dialogue.ground(assistant_engine.verify(result,s),s)
@app.get('/api/health')
def health():
 import time
 from security import METRICS
 return {'status':'ok','mode':os.getenv('FLOW_MODE','demo'),'uptimeSeconds':round(time.time()-METRICS['startedAt'],2)}

@app.get('/api/metrics')
def metrics():
 from security import METRICS
 lats=sorted(METRICS['latenciesMs'])
 n=len(lats)
 return {'requestsTotal':METRICS['requestsTotal'],'errorsTotal':METRICS['errorsTotal'],'latencyP50Ms':round(lats[n//2],2) if n else 0.0,'latencyP95Ms':round(lats[min(n-1,int(n*0.95))],2) if n else 0.0,'samples':n}

if Path('dist').exists():app.mount('/',StaticFiles(directory='dist',html=True))
