"""Short-lived local meeting proposals. Reads never commit a draft."""
from __future__ import annotations
from contextvars import ContextVar
from dataclasses import dataclass,field
import datetime as dt
import hashlib
import json
import re
import threading
import time
import uuid
from fastapi import HTTPException
from pydantic import BaseModel,ConfigDict,Field
from typing import Literal
from app_clock import local_now
from nlp_time import parse_iso,clock,window

principal=ContextVar("principal",default="loopback")
guard=threading.RLock()

@dataclass
class Memory:
    lock:object=field(default_factory=threading.RLock)
    awaiting:str=''
    expires:float=0
    previous:dict=field(default_factory=dict)
    revisions:dict=field(default_factory=dict)
    lang:str='en'
    suggestion:dict=field(default_factory=dict)
    pending:dict=field(default_factory=dict)
    slots:dict=field(default_factory=dict)
    prior_client:str=''
    voice_selection:dict=field(default_factory=dict)
    geo:dict=field(default_factory=dict)
    filter_text:str=''
    last_query:str=''

sessions={}

def session(thread, clear=False):
    if not thread:return Memory()
    if not isinstance(thread,str) or not re.fullmatch('[a-f0-9]{32}',thread):
        raise HTTPException(422,'Invalid conversation')
    key=principal.get(),thread
    now=time.monotonic()
    with guard:
        for k in list(sessions):
            if sessions[k].expires<=now:del sessions[k]
        if clear:
            sessions.pop(key,None)
            return Memory()
        if key not in sessions and len(sessions)>=256:
            del sessions[min(sessions,key=lambda x:sessions[x].expires)]
        m=sessions.setdefault(key,Memory())
        m.expires=now+900
        return m

class Decision(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    thread:str=Field(pattern='^[0-9a-f]{32}$')
    token:str=Field(pattern='^[0-9a-f]{32}$')
    decision:Literal['confirm','cancel']

def snapshot(s):
    subset={k:[{a:v for a,v in row.items() if a not in ('revision','stage') or (a=='revision' and v)}
               for row in s[k]] for k in ('clients','meetings','sites')}
    return hashlib.sha256(json.dumps(subset,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def conflicts(when,end,events,skip=None):
    import calendar_api,calendar_service
    return bool(calendar_service.conflicts(events,when,end,skip,calendar_api.policy()['buffer']))

def plan(q,s,m,clients,sites,move=False,language='en'):
    def clarify(text,**kw):
        return dict(kind='clarify',text=text,**kw)
    now=local_now()
    prior=m.slots
    length=re.search(r'\b(\d{1,3})\s*(minutes?|mins?|hours?)\b',q)
    requested=(int(length[1])*(60 if length[2].startswith('hour') else 1)) if length else (60 if re.search(r'\b(?:an?|one) hour\b',q) else 30 if 'half an hour' in q else prior.get('duration'))
    if requested is not None and (requested<15 or requested>240 or requested%15):return clarify('Choose a duration from 15 to 240 minutes in 15-minute steps.')
    date=window(q)
    hour=clock(q)
    if date and (date.stop-date.start!=dt.timedelta(days=1) or date.start.time()!=dt.time()):
        return clarify("Choose one calendar day and a time.")
    when=date.start.date() if date else prior.get('date')
    hour=hour or prior.get('time')
    selected=[c['id'] for c in clients] or prior.get('clients',[])
    if not sites:sites=prior.get('sites',[])
    m.pending={}
    m.slots=dict(date=when,time=hour,clients=selected,sites=sites,move=move,duration=requested)
    if not selected or not when or not hour:
        missing=[x for x,v in [('the client',selected),('the date',when),('a time with AM or PM',hour)] if not v]
        return clarify('Please specify '+' and '.join(missing)+'. Nothing has been saved.')
    if len(selected)!=len(set(selected)) or len(selected)>5 or (move and len(selected)!=1):
        m.slots={}
        return clarify('Choose a single meeting to move, or up to five clients for a new schedule.')
    if len(sites)>1:
        return clarify("Choose a single property ID for this plan.")
    start=dt.datetime.combine(when,hour)
    if start<=now:return clarify('Choose a future time.')
    people={c['id']:c for c in s['clients']}
    proposed=[]
    for cid in selected:
        if cid not in people:
            m.slots={}
            return clarify('The client has changed. Please select again.')
        existing=None
        duration=dt.timedelta(hours=1)
        if move:
            events=sorted([e for e in s['meetings'] if e.get('client')==cid and
                not e.get('completed') and parse_iso(e.get('time')) and parse_iso(e['time'])>now],
                key=lambda e:parse_iso(e['time']))
            if not events or (len(events)>1 and ('next' not in q or events[0]['time']==events[1]['time'])):
                return clarify('Choose one upcoming appointment to move.')
            existing=events[0]
            if existing.get('external') or existing.get('googleId') or existing.get('syncStatus') or existing.get('allDay'):
                return clarify('Open this synchronized or all-day event in the calendar to edit it.')
            site=existing['site']
            if sites and site not in sites:return clarify('The selected property differs from that appointment.')
            if existing.get('end'):
                stop=parse_iso(existing['end'])
                if not stop or not dt.timedelta() < stop-parse_iso(existing['time']) <= dt.timedelta(days=1):
                    return clarify('Review the recorded duration in Calendar before moving this meeting.')
                duration=stop-parse_iso(existing['time'])
        else:
            linked=[t['id'] for t in s['sites'] if cid in t['interests'] and t['interests'][cid] not in ('Closed','Rejected')]
            choices=sites or linked
            if len(choices)!=1:
                return clarify('Choose the property ID for '+people[cid]['name']+'.',choices=linked[:5])
            site=choices[0]
        if not any(t['id']==site and cid in t['interests'] for t in s['sites']):
            return clarify('Select an existing linked client and property. No relationship was changed.')
        if requested is not None:duration=dt.timedelta(minutes=requested)
        end=start+duration
        import calendar_api,calendar_service
        if calendar_service.outside_policy((start,end),calendar_api.policy()):return clarify('That interval is outside configured working time. Review the calendar settings or choose a different slot.')
        if conflicts(start,end,s['meetings'],existing['id'] if existing else None):
            return clarify('A recorded appointment overlaps that time. Choose a different slot.')
        item=dict(client=cid,site=site,time=start.isoformat(timespec='minutes'),end=end.isoformat(timespec='minutes'),
                  id=existing['id'] if existing else uuid.uuid4().hex,
                  title=existing['title'] if existing else 'Follow-up meeting')
        proposed.append(item)
        start=end
    token=uuid.uuid4().hex
    m.pending=dict(token=token,items=proposed,move=move,version=snapshot(s),expiry=time.monotonic()+300)
    return dict(kind='preview',text='Review the local schedule. Nothing has been saved or sent.',
                preview=dict(token=token,move=move,time=proposed[0]['time'],
                             items=[dict(**p,name=people[p['client']]['name']) for p in proposed]),
                clients=selected,sites=list(dict.fromkeys(p['site'] for p in proposed)))

def decide(body:Decision):
    import store
    m=session(body.thread)
    with m.lock,guard,store.lock:
        if sessions.get((principal.get(),body.thread)) is not m:raise HTTPException(409,'Session ended.')
        pending=m.pending
        if not pending or pending['token']!=body.token or pending['expiry']<=time.monotonic():
            raise HTTPException(409,'This preview expired or was already handled.')
        m.pending={}
        m.slots={}
        if body.decision=='cancel':return dict(cancelled=True,text='Preview cancelled. No changes made.')
        with store.db:
            store.db.execute('BEGIN IMMEDIATE')
            s=store.state()
            import server
            if pending['version']!=snapshot(server.get()):
                raise HTTPException(409,'The records changed. Please prepare a new preview.')
            if pending.get('operation')=='edit':
                item=pending['items'][0]
                server._change(dict(kind='meetings',row=dict(id=item['id'],revision=item.get('revision',0),**pending['patch'])))
                return dict(text='Updated the reviewed local appointment.',ids=[item['id']])
            if pending.get('operation')=='complete':
                item=pending['items'][0]
                server._change(dict(kind='meetings',row=dict(id=item['id'],revision=item.get('revision',0)),complete=pending['outcome']))
                return dict(text='Recorded outcome: '+pending['outcome'],ids=[item['id']])
            if pending.get('operation')=='cancel':
                ids={p['id'] for p in pending['items']}
                for event in s['meetings']:
                    if event['id'] in ids:
                        if event.get('completed') or event.get('googleId') or event.get('syncStatus'):raise HTTPException(409,'This meeting must be reviewed in the calendar.')
                        s['calendarChanges'].insert(0,{**event,'action':'Deleted','at':local_now().isoformat(timespec='seconds'),'previous':event['time']})
                s['meetings']=[e for e in s['meetings'] if e['id'] not in ids]
                store.db.execute('UPDATE state SET content=? WHERE id=1',(json.dumps(s),))
                m.previous={'events':[]}
                return dict(text='Cancelled the selected local meeting. No external calendar was changed.',ids=list(ids))
            for item in pending['items']:
                start=parse_iso(item['time'])
                import calendar_api,calendar_service
                events,_=calendar_api.calendar_events(s)
                if start<=local_now() or calendar_service.outside_policy((start,parse_iso(item['end'])),calendar_api.policy()) or conflicts(start,parse_iso(item['end']),events,item['id']):
                    raise HTTPException(409,'Time unavailable. Review the calendar.')
                old=next((e for e in s['meetings'] if e['id']==item['id']),None)
                if bool(old)!=pending['move']:
                    raise HTTPException(409,'Meeting changed. Prepare a new preview.')
                row=dict(**item,revision=(old or {}).get('revision',0)+1)
                previous=old['time'] if old else ''
                if old:old.update(row)
                else:s['meetings'].append(row)
                s['calendarChanges'].insert(0,dict(action='Rescheduled' if old else 'Created',
                    at=local_now().isoformat(timespec='seconds'),previous=previous,**item))
            s['calendarChanges']=s['calendarChanges'][:500]
            store.db.execute('UPDATE state SET content=? WHERE id=1',(json.dumps(s),))
            actual={r['id']:r for r in store.state()['meetings']}
            if any(not p.items()<=actual[p['id']].items() for p in pending['items']):
                raise HTTPException(409,'Verification failed. Changes rolled back.')
        m.previous={'events':[p['id'] for p in pending['items']]}
        return dict(text=f"Saved {len(pending['items'])} local meeting(s). No external messages or events sent.",
                    ids=[p['id'] for p in pending['items']])
