"""Read-only insights and explicitly refreshed Google calendar cache."""
import datetime as dt,io,json,re,uuid
from fastapi import APIRouter,HTTPException
from fastapi.responses import Response
from pydantic import BaseModel,Field,ConfigDict
import store,calendar_service as insights
from app_clock import local_now
from meeting_plans import principal

def owner():
    import os
    return 'demo' if os.environ.get('FLOW_MODE','demo')=='demo' and principal.get()=='loopback' else 'oidc:'+principal.get()

def owns(key):
    with store.lock:
        row=store.db.execute("SELECT owner FROM calendar_owners WHERE id=?",(key,)).fetchone()
        return (row[0] if row else 'demo')==owner()

router=APIRouter(prefix='/api')

def snapshot():
    from server import get
    return get()

def calendar_events(s):
    with store.lock:
        cached=store.db.execute("SELECT payload,updated FROM provider_windows WHERE owner=?",(owner(),)).fetchone()
    if not cached:return s['meetings'],None
    window=json.loads(cached[0]);events=window['events']
    ids={e.get('googleId') for e in events};calendar=window.get('calendarId','primary')
    local=[e for e in s['meetings'] if not e.get('googleId') or e.get('calendarId','primary')!=calendar or (e.get('syncStatus')=='Pending') or (e.get('googleId') not in ids and not window['from']<=e['time'][:10]<window['until'])]
    pending={e.get('googleId') for e in local}
    return local+[e for e in events if e.get('googleId') not in pending],cached[1]

def install():
    with store.lock,store.db:
        store.db.execute('CREATE TABLE IF NOT EXISTS provider_windows(owner TEXT PRIMARY KEY,payload TEXT,updated TEXT)')
        store.db.execute('CREATE TABLE IF NOT EXISTS calendar_settings(id INTEGER PRIMARY KEY,payload TEXT)')
        store.db.execute('CREATE TABLE IF NOT EXISTS calendar_reminders(principal TEXT,key TEXT,action TEXT,until TEXT,updated TEXT,PRIMARY KEY(principal,key))')
        store.db.execute('CREATE TABLE IF NOT EXISTS reminder_actions(seq INTEGER PRIMARY KEY,principal TEXT,key TEXT,action TEXT,at TEXT)')
        store.db.execute('CREATE INDEX IF NOT EXISTS reminder_by_user ON reminder_actions(principal,seq)')
        store.db.execute('CREATE TABLE IF NOT EXISTS calendar_sync_log(id TEXT PRIMARY KEY,attempts INTEGER,error TEXT,at TEXT)')
        store.db.execute('CREATE TABLE IF NOT EXISTS calendar_conflicts(id TEXT PRIMARY KEY,payload TEXT)')

        store.db.execute("CREATE TABLE IF NOT EXISTS calendar_owners(id TEXT PRIMARY KEY,owner TEXT NOT NULL)")
        store.db.execute("CREATE TABLE IF NOT EXISTS calendar_sync(id TEXT PRIMARY KEY,payload TEXT,status TEXT,created TEXT)")
        if 'owner' not in {r[1] for r in store.db.execute('PRAGMA table_info(calendar_sync)')}:
            store.db.execute("ALTER TABLE calendar_sync ADD COLUMN owner TEXT NOT NULL DEFAULT 'demo'")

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
def calendar_insights(day:str='',lead:int=30):
    s=snapshot();s['meetings'],updated=calendar_events(s)
    try:result=insights.calendar_insights(s,day or None)
    except ValueError:raise HTTPException(422,'Use a valid ISO date')
    from meeting_plans import principal
    now=local_now()
    with store.lock:
        hidden={k for k,a,t in store.db.execute('SELECT key,action,until FROM calendar_reminders WHERE principal=?',(principal.get(),)) if a in ('Dismiss','Completed') or (a=='Snooze' and t>now.isoformat())}
    start=dt.date.fromisoformat(result['day'])
    events=sorted(s['meetings'],key=lambda e:e['time'])
    with store.lock:
        result['reminderHistory']=[dict(key=k,action=a,at=t) for k,a,t in store.db.execute('SELECT key,action,at FROM reminder_actions WHERE principal=? ORDER BY seq DESC LIMIT 100',(principal.get(),))]
    result['week']=[e for e in events if start<=insights.interval(e)[0].date()<start+dt.timedelta(days=7)]
    result['upcomingReminders']=[e for e in events if not e.get('completed') and now<=insights.interval(e)[0]<=now+dt.timedelta(minutes=max(1,min(10080,lead))) and e['id']+'@'+e['time'] not in hidden]
    for event in result['upcomingReminders']:
        event['alertKey']=event['id']+'@'+event['time']
    with store.lock:
        delivered={k for k,a,t in store.db.execute('SELECT key,action,until FROM calendar_reminders WHERE principal=?',(principal.get(),)) if a=='Delivered' or (a=='Claim' and t>now.isoformat())}
    for event in result['upcomingReminders']:
        event['notified']=event['alertKey'] in delivered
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
    calendarId:str=Field(default='primary',min_length=1,max_length=500)

@router.post('/calendar/refresh')
def refresh(body:CalendarWindow):
    try:
        start=dt.date.fromisoformat(body.start);end=dt.date.fromisoformat(body.until)
        if not 0<(end-start).days<=736:raise ValueError()
        s=snapshot();clients={c['id'] for c in s['clients']};sites={t['id'] for t in s['sites']};seen=set()
        for e in body.events:
            if not all(isinstance(e.get(k),str) for k in ('id','time','title','client','site','googleId')) or not insights.interval(e):raise ValueError()
            if e['id'] in seen or len(e['title'])>500 or len(e['googleId'])>512 or e.get('calendarId',body.calendarId)!=body.calendarId:raise ValueError()
            seen.add(e['id'])
            if e['client'] and e['client'] not in clients:raise ValueError()
            if e['site'] and e['site'] not in sites:raise ValueError()
    except (ValueError,TypeError,KeyError):raise HTTPException(422,'Invalid calendar refresh')
    with store.lock,store.db:
        state=store.state();changes=[];remote={e['googleId']:e for e in body.events}
        for e in state['meetings']:
            key=e.get('googleId')
            if not key or not owns(e['id']) or e.get('calendarId','primary')!=body.calendarId:continue
            r=remote.get(key)
            if e.get('syncStatus')=='Pending':
                if (r and (not e.get('updated') or e.get('updated')!=r.get('updated'))) or (not r and body.start<=e['time'][:10]<body.until):
                    store.db.execute('INSERT OR REPLACE INTO calendar_conflicts VALUES(?,?)',(e['id'],json.dumps(dict(local=e.copy(),remote=r,revision=e.get('revision',0)))))
                continue
            if r:
                previous=e['time']
                edited=any(e.get(k)!=r.get(k) for k in ('time','end','title','allDay','timezone','location','updated'))
                if edited:
                    for k in ('time','end','title','allDay','timezone','updated','location','recurringEventId'):
                        if k in r:e[k]=r[k]
                    e['revision']=e.get('revision',0)+1
                    changes.append(dict(id=e['id'],action='Google updated',title=e['title'],time=e['time'],previous=previous,client=e['client'],site=e['site'],at=local_now().isoformat(timespec='seconds')))
                e['remoteStatus']='Current'
            elif body.start<=e['time'][:10]<body.until:
                # Keep CRM completion/history and flag remote absence; never silently delete.
                e['remoteStatus']='Missing remotely — review before syncing'
        state.setdefault('calendarChanges',[])[:0]=changes
        store.db.execute('UPDATE state SET content=? WHERE id=1',(json.dumps(state),))
        store.db.execute('INSERT OR REPLACE INTO provider_windows VALUES(?,?,?)',(owner(),json.dumps({'from':body.start,'until':body.until,'events':body.events,'calendarId':body.calendarId}),local_now().isoformat(timespec='seconds')))
    from server import get
    return dict(state=get(),updated=len(changes),source='Explicit browser Google refresh; no external events were changed')

@router.post('/calendar/disconnect')
def disconnect():
    with store.lock,store.db:store.db.execute('DELETE FROM provider_windows WHERE owner=?',(owner(),))
    return dict(disconnected=True)

@router.get('/calendar/sync-status')
def sync_status():
    with store.lock:
        rows=[dict(id=i,attempts=n,error=e,at=a) for i,n,e,a in store.db.execute('SELECT * FROM calendar_sync_log WHERE id IN (SELECT id FROM calendar_sync WHERE owner=?) ORDER BY at DESC LIMIT 50',(owner(),))]
        pending=store.db.execute("SELECT COUNT(*) FROM calendar_sync WHERE status='pending' AND owner=?",(owner(),)).fetchone()[0]
        conflicts=[dict(id=i,**json.loads(p)) for i,p in store.db.execute('SELECT * FROM calendar_conflicts') if owns(i)]
    return dict(pending=pending,attempts=rows,conflicts=conflicts)

class SyncFailure(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:str=Field(max_length=128)
    error:str=Field(max_length=500)

@router.post('/calendar/sync-failure')
def sync_failure(body:SyncFailure):
    with store.lock,store.db:
        if not store.db.execute("SELECT 1 FROM calendar_sync WHERE id=? AND status='pending' AND owner=?",(body.id,owner())).fetchone():raise HTTPException(404,'Pending operation not found')
        # Never persist provider bodies or credentials supplied by the browser.
        store.db.execute('INSERT INTO calendar_sync_log VALUES(?,1,?,?) ON CONFLICT(id) DO UPDATE SET attempts=attempts+1,error=excluded.error,at=excluded.at',(body.id,'Provider write failed. Reconnect, refresh and review conflicts.',local_now().isoformat(timespec='seconds')))
    return dict(pending=True)

class Resolution(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:str
    revision:int
    choice:str

@router.post('/calendar/resolve')
def resolve(body:Resolution):
    if body.choice not in ('local','remote'):raise HTTPException(422,'Choose local or remote')
    with store.lock,store.db:
        record=store.db.execute('SELECT payload FROM calendar_conflicts WHERE id=?',(body.id,)).fetchone()
        if not record or not owns(body.id):raise HTTPException(404,'Conflict no longer exists')
        conflict=json.loads(record[0]);s=store.state();e=next((e for e in s['meetings'] if e['id']==body.id),None)
        if not e or e.get('revision',0)!=body.revision or conflict['revision']!=body.revision:raise HTTPException(409,'Meeting changed. Refresh the provider before resolving.')
        remote=conflict['remote']
        if not remote:raise HTTPException(409,'Remote event is missing. It will not be recreated automatically. Review the original in Google Calendar.')
        pending=[(i,json.loads(p)) for i,p in store.db.execute("SELECT id,payload FROM calendar_sync WHERE status='pending' AND owner=?",(owner(),)) if json.loads(p)['row']['id']==body.id]
        e['updated']=remote.get('updated')
        if body.choice=='remote':
            for key in ('time','end','title','allDay','timezone','location','recurringEventId'):
                if key in remote:e[key]=remote[key]
            e['syncStatus']='Synchronized'
            for i,_ in pending:store.db.execute("UPDATE calendar_sync SET status='superseded' WHERE id=?",(i,))
        else:
            for i,p in pending:
                p['row']['updated']=remote.get('updated');store.db.execute('UPDATE calendar_sync SET payload=? WHERE id=?',(json.dumps(p),i))
        e['revision']=e.get('revision',0)+1
        s.setdefault('calendarChanges',[]).insert(0,dict(id=e['id'],action='Conflict resolved: '+body.choice,title=e['title'],time=e['time'],client=e['client'],site=e['site'],at=local_now().isoformat(timespec='seconds')))
        store.db.execute('UPDATE state SET content=? WHERE id=1',(json.dumps(s),))
        store.db.execute('DELETE FROM calendar_conflicts WHERE id=?',(body.id,))
    from server import get
    return get()


@router.post('/calendar/reminder')
def reminder(body:dict):
    from meeting_plans import principal
    if body.get('action') not in ('Dismiss','Snooze','Completed','Claim','Delivered','Retry') or not isinstance(body.get('key'),str) or len(body['key'])>1024:raise HTTPException(422,'Invalid reminder')
    now=local_now()
    with store.lock,store.db:
        key,action,user=body['key'],body['action'],principal.get()
        prior=store.db.execute('SELECT action,until FROM calendar_reminders WHERE principal=? AND key=?',(user,key)).fetchone()
        if action=='Claim' and prior and (prior[0] in ('Completed','Delivered','Dismiss') or prior[1]>now.isoformat()):return dict(saved=False)
        if action in ('Delivered','Retry') and (not prior or prior[0]!='Claim'):return dict(saved=False)
        until=now+dt.timedelta(seconds={'Claim':90,'Snooze':300}.get(action,0))
        store.db.execute('INSERT OR REPLACE INTO calendar_reminders VALUES(?,?,?,?,?)',(user,key,action,until.isoformat(),now.isoformat()))
        if action!='Claim':
            store.db.execute('INSERT INTO reminder_actions(principal,key,action,at) VALUES(?,?,?,?)',(user,key,action,now.isoformat()))
    return {'saved':True}
