import openai_tools
from dotenv import load_dotenv
load_dotenv()
from store import *
from fastapi import FastAPI,UploadFile,Form,HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from relationships import decide,stage
import re,requests,concurrent.futures,uuid,numpy as np
app=FastAPI()
app.add_middleware(CORSMiddleware,allow_origins=['https://localhost','capacitor://localhost'],allow_methods=['GET','POST'],allow_headers=['Content-Type'])
pool=concurrent.futures.ThreadPoolExecutor(1)
tasks={}
@app.get('/api/state')
def get():
 s=state()
 for c in s['clients']:c['stage']=stage(s,c['id'])
 with lock:
  metadata=[json.loads(x) for x, in db.execute("select json_remove(meta,'$.regions') from photos order by rowid desc")]
 with lock:s.update(projects=ledger.records(db),assistantVersion=4,cloudReady=openai_tools.ready())
 return dict(**s,photos=metadata,google=os.getenv('GOOGLE_CLIENT_ID',''),maps=os.getenv('GOOGLE_MAPS_BROWSER_KEY',''))
@app.post('/api/change')
def change(body:dict):
 with lock:
  s=state()
  kind=body['kind']
  r=body['row']
  if kind not in ('clients','sites','meetings'):raise HTTPException(400,'Unknown record')
  a=s[kind]
  r.pop('stage',None)
  before=next((x.copy() for x in a if x['id']==r['id']),None)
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
   elif newly_sold and outcome=='Confirmed':site['soldAt']=dt.datetime.now().isoformat(timespec='seconds')
   r.update(outcome=outcome,completed=dt.datetime.now().isoformat(timespec='seconds'))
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
   elif original['status']!='Sold' or original['client']!=primary:r['soldAt']=dt.datetime.now().isoformat(timespec='seconds')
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
   s['calendarChanges'].insert(0,dict(action=action,at=dt.datetime.now().isoformat(timespec='seconds'),title=r['title'],time=r['time'],previous=before['time'] if before else '',client=r['client'],site=r['site'],id=r['id']))
   s['calendarChanges']=s['calendarChanges'][:500]
  save(s)
 return get()
@app.get('/api/media/{key}')
def media(key:str):
 if not re.fullmatch('[a-f0-9]{64}(-sm)?([.]jpg)?',key) or not (root/key).exists():raise HTTPException(404)
 return FileResponse(root/key,media_type='image/jpeg' if key.endswith('.jpg') else Image.MIME.get(Image.open(root/key).format,'application/octet-stream'))
@app.get('/api/address')
def address(lat:float,lon:float):
 key=os.getenv('GEOCODING_KEY')
 if key:
  try:return requests.get('https://maps.googleapis.com/maps/api/geocode/json',params={'latlng':f'{lat},{lon}','key':key},timeout=5).json()['results'][0]['formatted_address']
  except Exception:pass
 if abs(lat-12.97)<.016 and abs(lon-77.513)<.015:return 'Nagarbhavi, Bengaluru (approx.)'
 return ''
def match(m):
 x,y=m.get('lat'),m.get('lon')
 if x is None or y is None:return ''
 a=m.get('accuracy')
 if a is None or not 0<a<=12:return ''
 delta=a/108000
 sites=[t['id'] for t in state()['sites'] if abs(t['area']/float(t['record'])-1)<=.1 and all(inside(t['polygon'],x+u,y+v) for u in (-delta,delta) for v in (-delta,delta))]
 return sites[0] if len(sites)==1 else ''
@app.post('/api/check')
def check(file:UploadFile,info:str=Form('{}')):
 try:
  raw=file.file.read(30000001)
  if len(raw)>30000000:raise ValueError('30 MB maximum')
  m=inspect(raw)
  for k,v in json.loads(info).items():
   if k in ('lat','lon','accuracy','date'):m[k]=v
  m['site']=match(m)
  with lock:m['duplicate']=bool(db.execute('select 1 from photos where id=?',(m['id'],)).fetchone())
  m['origin']='GPS' if m['lat']!=None else 'Site centre'
  return m
 except Exception as e:raise HTTPException(400,'Check image format or size. '+str(e))
@app.post('/api/add')
def add(file:UploadFile,info:str=Form()):
 raw=file.file.read(30000001)
 m=json.loads(info)
 if len(raw)>30000000 or hashlib.sha256(raw).hexdigest()!=m['id']:raise HTTPException(400,'File changed')
 t=next((t for t in state()['sites'] if t['id']==m['site']),None)
 if not any(c['id']==m.get('client') for c in state()['clients']):raise HTTPException(400,'Choose a client first')
 if not t and m['site']!='pending':raise HTTPException(400,'Select a site')
 if not t:
  m['site']='Pending-'+m['id'][:7]
  if m.get('lat') is None:m.update(origin='No GPS',lat=None,lon=None)
 elif m.get('lat') is None:m.update(lat=t['lat'],lon=t['lon'],origin='Site centre')
 if not m.get('address'):m['address']=(address(m['lat'],m['lon']) if m.get('lat') is not None else '') or (t['name'] if t else 'Location unverified')
 key=uuid.uuid4().hex
 tasks[key]=pool.submit(process,raw,m)
 return key
@app.get('/api/job/{key}')
def job(key:str):
 f=tasks[key]
 if not f.done():return 'pending'
 if f.exception():return 'failed'
 return 'indexed' if f.result() else 'duplicate'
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
 with lock,db:
  s=state()
  t=next((t for t in s['sites'] if t['id']==body['site']),None)
  found=db.execute('select meta from photos where id=?',(body['id'],)).fetchone()
  if not t or not found or body.get('verified')!=True:raise HTTPException(400,'Verify the site number first')
  m=json.loads(found[0])
  m.update(site=t['id'],manual=True)
  if m.get('ref'):m['notes']='Approximate listing location. Parcel linked manually.'
  if m.get('client') and not t['client'] and t['status']=='Available':t.update(status='Reserved',client=m['client'])
  ensure_link(t,m.get('client'))
  db.execute('update state set content=?',(json.dumps(s),))
  db.execute('update photos set meta=? where id=?',(json.dumps(m),m['id']))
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

def rank_photos(q,allowed=None,use_notes=True,all_scores=False):
 s=state()
 q=q.lower().strip()
 photos=[(m,v) for m,v in rows() if allowed is None or m['id'] in allowed]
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
   photos=[(m,v) for m,v in photos if loc(m['address']) or loc(sites[m['site']]['name'])]
   q=q.replace(area,'')
 def keep(fn):
  nonlocal photos
  photos=[(m,v) for m,v in photos if fn(m,sites[m['site']])]
 if re.search(r'(?:latest|most recent|last) (?:meeting|visit)',q):
  past=[e for e in s['meetings'] if e.get('completed') or e['time']<=dt.datetime.now().isoformat()]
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
 q=re.sub(r"\b(show|find|me|who|whose|which|was|is|client|associated|with|plots?|images?|one|beside|linked|to|remember|recall|seeing|there|where|had|seen|could|look|up|pull|showing|shows|featuring|vacant|land|lot|by|can|you|i|saw|landmarks?|the|site[s]?|property|properties|all|that|has|containing|contains|photos?|photographs?|pictures?|of|a|an|in|near|for|my|please|having|next to)\b|'s|[?.!]"," ",q)
 # Keep paired colours together when they describe a shared object.
 hue='black|white|red|orange|blue|green|yellow|brown|gray|grey|pink|purple'
 q=re.sub(r'\b('+hue+r')\s+and\s+(?=(?:'+hue+r')\s+\w+)',r'\1 ',q)
 terms=[landmark_words(' '.join(x.split())) for x in re.split(r'\band\b|,',q) if x.strip()]
 if not photos:return []
 if not terms:return [dict(id=m['id'],score=None) for m,v in photos]
 terms=terms[:6]
 scores=vision.similarity(photos,terms)
 # Preserve the complete relationship as well as its separate components.
 joint=vision.similarity(photos,[' and '.join(terms)])[:,0] if len(terms)>1 else None
 for i,(m,v) in enumerate(photos):
  for j,t in enumerate(terms):
   if re.search(r'\b(road|street|lane)\b',t):scores[i,j]+=.016*(vision.road_score(v)-.5)
   if any(w in t.split() for w in m['objects']):scores[i,j]+=.018
   if use_notes and m.get('landmark'):scores[i,j]+=landmark_score(t,m['landmark'])
 rank=.55*scores.min(1)+.45*scores.mean(1)
 if joint is not None:rank=.75*rank+.25*joint
 return [dict(id=photos[i][0]['id'],score=round(float(rank[i]),3)) for i in np.argsort(-rank)[:None if all_scores else 12] if all_scores or rank[i]>=max(rank)-.045]
from questions import answer
from speech import speak as local_speak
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

@app.post('/api/ask')
def ask(body:dict):
 query=str(body.get('q','')).strip()[:450]
 if not query:raise HTTPException(400,'Enter a question')
 s=get()
 google=body.get('google')
 if google:
  # De-duplicate synced events, including ones moved or removed remotely.
  s['meetings']=[e for e in s['meetings'] if not e.get('googleId') or (not google['from']<=e['time'][:10]<=google['until'] and not any(g.get('googleId')==e['googleId'] for g in google['events']))]+google['events']
  s['googleLive']=True
 ctx=body.get('context') or {}
 result=assistant_engine.run(query,s,rank_photos,ctx,body.get('cloud') or {},root)
 result['query']=query
 result['lookupVersion']=4
 if result['kind']=='records' and len(result.get('clients',[]))==1 and result.get('sites'):
  cid=result['clients'][0]
  upcoming=sorted([e for e in s['meetings'] if e['client']==cid and not e.get('completed') and e['time']>=dt.datetime.now().isoformat()],key=lambda e:e['time'])
  result['hasCalendar']=True
  result['events']=[dict(e,phase='Next appointment') for e in upcoming[:1]]
  from questions import fmt
  result['text']+=(' Next meeting on '+fmt(upcoming[0])+'.' if upcoming else ' No upcoming meeting recorded.')
 if result['kind']=='calendar' or result.get('hasCalendar'):
  result['source']='Google Calendar + FlowFiles · ±1 year' if google else 'FlowFiles calendar'
  if google and not result.get('events') and not result.get('draft'):result['text']+=' Google Calendar checked within one year either side of today.'
 elif result['kind']=='changes':result['source']='Google Calendar + FlowFiles history' if google else 'FlowFiles change history'
 else:result['source']='FlowFiles'
 if result.get('projects') is not None:result['source']='FlowFiles projects'
 return assistant_engine.verify(result,s)
if Path('dist').exists():app.mount('/',StaticFiles(directory='dist',html=True))
