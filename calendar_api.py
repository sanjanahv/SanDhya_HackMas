"""Read-only insights and explicitly refreshed Google calendar cache."""
import datetime as dt,io,json,re,uuid
from fastapi import APIRouter,HTTPException
from fastapi.responses import Response
from pydantic import BaseModel,Field,ConfigDict
import store,calendar_service as insights
from app_clock import local_now
router=APIRouter(prefix='/api')

def snapshot():
    from server import get
    s=get()
    with store.lock:
        s['activity']=[dict(kind=k,id=i,at=a,before=json.loads(b or '{}'),after=json.loads(c or '{}')) for k,i,a,b,c in store.db.execute('SELECT kind,record_id,at,before_json,after_json FROM activity ORDER BY seq')]
    return s

def calendar_events(s):
    with store.lock:
        cached=store.db.execute("SELECT payload,updated FROM calendar_cache WHERE id=1").fetchone()
    if not cached:return s['meetings'],None
    window=json.loads(cached[0]);events=window['events']
    ids={e.get('googleId') for e in events}
    local=[e for e in s['meetings'] if not e.get('googleId') or (e.get('syncStatus')=='Pending') or (e.get('googleId') not in ids and not window['from']<=e['time'][:10]<window['until'])]
    pending={e.get('googleId') for e in local}
    return local+[e for e in events if e.get('googleId') not in pending],cached[1]

def install():
    with store.lock,store.db:
        store.db.execute('CREATE TABLE IF NOT EXISTS calendar_cache(id INTEGER PRIMARY KEY,payload TEXT,updated TEXT)')
        store.db.execute('CREATE TABLE IF NOT EXISTS calendar_settings(id INTEGER PRIMARY KEY,payload TEXT)')
        store.db.execute('CREATE TABLE IF NOT EXISTS calendar_reminders(principal TEXT,key TEXT,action TEXT,until TEXT,updated TEXT,PRIMARY KEY(principal,key))')

class CalendarPolicy(BaseModel):
    model_config=ConfigDict(extra='forbid')
    start:int=Field(default=9,ge=0,le=23)
    end:int=Field(default=18,ge=1,le=24)
    buffer:int=Field(default=0,ge=0,le=120)
    breakStart:str|None=None
    breakEnd:str|None=None
    weekdays:list[int]=Field(default_factory=lambda:list(range(7)),max_length=7)

@router.get('/calendar/policy')
def policy():
    with store.lock:row=store.db.execute('SELECT payload FROM calendar_settings WHERE id=1').fetchone()
    return json.loads(row[0]) if row else CalendarPolicy().model_dump()

@router.post('/calendar/policy')
def save_policy(body:CalendarPolicy):
    if body.start>=body.end or len(set(body.weekdays))!=len(body.weekdays) or any(d<0 or d>6 for d in body.weekdays):raise HTTPException(422,'Check working hours and weekdays')
    if bool(body.breakStart)!=bool(body.breakEnd):raise HTTPException(422,'Choose both break times')
    if body.breakStart:
        try:
            if dt.time.fromisoformat(body.breakStart)>=dt.time.fromisoformat(body.breakEnd):raise ValueError()
        except ValueError:raise HTTPException(422,'Invalid break interval')
    data=body.model_dump()
    with store.lock,store.db:store.db.execute('INSERT OR REPLACE INTO calendar_settings VALUES(1,?)',(json.dumps(data),))
    return data

@router.get('/calendar/insights')
def calendar_insights(day:str=''):
    s=snapshot();s['meetings'],updated=calendar_events(s)
    try:result=insights.calendar_insights(s,day or None)
    except ValueError:raise HTTPException(422,'Use a valid ISO date')
    result['googleRefreshedAt']=updated
    if updated:result['source']='Local records + last browser Google refresh; refresh before relying on availability'
    return result

@router.get('/calendar/availability')
def availability(day:str,duration:int=60):
    s=snapshot();events,updated=calendar_events(s)
    p=policy()
    try:result=insights.availability(events,day,duration,p['start'],p['end'],p['buffer'],p['breakStart'],p['breakEnd'],p['weekdays'])
    except ValueError as e:raise HTTPException(422,str(e))
    result['googleRefreshedAt']=updated
    return result

class ConflictCheck(BaseModel):
    model_config=ConfigDict(extra='forbid')
    time:str
    end:str|None=None
    id:str|None=None

@router.post('/calendar/conflicts')
def conflict_check(body:ConflictCheck):
    event=dict(time=body.time,end=body.end)
    span=insights.interval(event)
    if not span:raise HTTPException(422,'Invalid meeting interval')
    events,updated=calendar_events(snapshot())
    p=policy();ids=insights.conflicts(events,*span,skip=body.id,buffer=p['buffer'])
    outside=insights.outside_policy(span,p)
    return dict(conflicts=ids,outsideHours=outside,googleRefreshedAt=updated,
                details=[dict(id=e['id'],title=e['title'],time=e['time'],end=e.get('end'),overlapMinutes=max(0,int((min(span[1],insights.interval(e)[1])-max(span[0],insights.interval(e)[0])).total_seconds()/60))) for e in events if e['id'] in ids],buffer=p['buffer'])

class CalendarWindow(BaseModel):
    model_config=ConfigDict(extra='forbid',populate_by_name=True)
    start:str=Field(alias='from')
    until:str
    events:list[dict]=Field(max_length=2000)

@router.post('/calendar/refresh')
def refresh(body:CalendarWindow):
    try:
        start=dt.date.fromisoformat(body.start);end=dt.date.fromisoformat(body.until)
        if not 0<(end-start).days<=736:raise ValueError()
        s=snapshot();clients={c['id'] for c in s['clients']};sites={t['id'] for t in s['sites']};seen=set()
        for e in body.events:
            if not all(isinstance(e.get(k),str) for k in ('id','time','title','client','site','googleId')) or not insights.interval(e):raise ValueError()
            if e['id'] in seen or len(e['title'])>500 or len(e['googleId'])>512:raise ValueError()
            seen.add(e['id'])
            if e['client'] and e['client'] not in clients:raise ValueError()
            if e['site'] and e['site'] not in sites:raise ValueError()
    except (ValueError,TypeError,KeyError):raise HTTPException(422,'Invalid calendar refresh')
    with store.lock,store.db:
        state=store.state();changes=[];remote={e['googleId']:e for e in body.events}
        for e in state['meetings']:
            key=e.get('googleId')
            if not key or e.get('syncStatus')=='Pending':continue
            r=remote.get(key)
            if r:
                previous=e['time']
                edited=any(e.get(k)!=r.get(k) for k in ('time','end','title','allDay','timezone'))
                if edited:
                    for k in ('time','end','title','allDay','timezone','updated'):
                        if k in r:e[k]=r[k]
                    e['revision']=e.get('revision',0)+1
                    changes.append(dict(id=e['id'],action='Google updated',title=e['title'],time=e['time'],previous=previous,client=e['client'],site=e['site'],at=local_now().isoformat(timespec='seconds')))
                e['remoteStatus']='Current'
            elif body.start<=e['time'][:10]<body.until:
                # Keep CRM completion/history and flag remote absence; never silently delete.
                e['remoteStatus']='Missing remotely — review before syncing'
        state.setdefault('calendarChanges',[])[:0]=changes
        store.db.execute('UPDATE state SET content=? WHERE id=1',(json.dumps(state),))
        store.db.execute('INSERT OR REPLACE INTO calendar_cache VALUES(1,?,?)',(json.dumps({'from':body.start,'until':body.until,'events':body.events}),local_now().isoformat(timespec='seconds')))
    from server import get
    return dict(state=get(),updated=len(changes),source='Explicit browser Google refresh; no external events were changed')

