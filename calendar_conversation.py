"""Additional calendar reads and cancellation previews using Phase 2 sessions."""
import datetime as dt,re,time,uuid
import meeting_plans as plans
import calendar_service as insights
from app_clock import local_now
from nlp_time import window,parse_iso

def route(q,s,m,threaded,raw=None):
    edit=re.fullmatch(r"(?:please )?(?:change|edit|set|update) (?:the )?(title|location|notes|next steps|follow[- ]up date) (?:of|for|on) (?:my |the )?(next|last|previous) (?:meeting|appointment|visit) to (.+)",q)
    if threaded and edit:
        field,which,value=edit.groups()
        key={'title':'title','location':'location','notes':'notes','next steps':'nextSteps','follow up date':'followUp','follow-up date':'followUp'}[field]
        if raw and key!='followUp':
            original=re.search(r'(?:meeting|appointment|visit) to (.+)$',raw.strip(),re.I)
            if original:value=original[1].strip()
        if key=='followUp':
            span=window(value)
            if not span or span.stop-span.start!=dt.timedelta(days=1):return dict(kind='clarify',text='Provide one follow-up date.')
            value=span.start.date().isoformat()
        future=which=='next'
        rows=sorted([e for e in s['meetings'] if (parse_iso(e['time'])>local_now())==future and (not future or not e.get('completed'))],key=lambda e:parse_iso(e['time']),reverse=not future)
        if not rows or len(rows)>1 and rows[0]['time']==rows[1]['time']:return dict(kind='clarify',text='Choose a specific meeting in Calendar.')
        event=rows[0]
        if event.get('external') or event.get('googleId') or event.get('syncStatus'):return dict(kind='clarify',text='Edit linked meetings in Calendar.')
        token=uuid.uuid4().hex
        m.slots={}
        m.pending=dict(operation='edit',token=token,items=[event],patch={key:value},version=plans.snapshot(s),expiry=time.monotonic()+300)
        name=next(c['name'] for c in s['clients'] if c['id']==event['client'])
        preview=dict(operation='edit',token=token,time=event['time'],items=[dict(event,name=name,end=event.get('end') or insights.interval(event)[1].isoformat(timespec='minutes'))])
        return dict(kind='preview',text=f"Replace {field} from {event.get(key) or 'empty'} to {value}?",preview=preview,clients=[event['client']],sites=[event['site']])
    if (re.search(r'\bfree\b',q) and re.search(r'\b(time|slots?|calendar|tomorrow|today|week|friday|monday|tuesday|wednesday|thursday|saturday|sunday|lunch)\b',q)) or re.search(r'\b(available slots?|availability|earliest available meeting|do i have time for)\b',q):
        if re.search(r'\b(with|for client|for buyer)\b',q):return dict(kind='clarify',text='These are workspace availability slots. Please ask client-specific scheduling separately.')
        span=window(q);start=span.start.date() if span else local_now().date();stop=span.stop.date() if span else start+dt.timedelta(days=1)
        length=re.search(r'\b(\d+)[ -]*(?:minute|min|hour)',q);duration=int(length[1])*(60 if 'hour' in length[0] else 1) if length else 60
        after=re.search(r'\bafter (\d{1,2}) ?(am|pm)\b',q)
        exact=re.search(r'\bat (\d{1,2})(?::(\d\d))?\s*(am|pm)?\b',q)
        requested=None
        if exact:
            if not length:
                return dict(kind='clarify',text='How many minutes should I check at that time? Include the date and start time with the duration.')
            h,minute=int(exact[1]),int(exact[2] or 0)
            if (not exact[3] and (h<=12 or h>23)) or (exact[3] and not 1<=h<=12) or minute>=60 or minute%15:
                return dict(kind='clarify',text='Use a quarter-hour start time with AM or PM.')
            if exact[3]:h=h%12+(12 if exact[3]=='pm' else 0)
            requested=f'{h:02}:{minute:02}'
        import calendar_api
        p=calendar_api.policy()
        lo=max(p['start'],(int(after[1])%12+(12 if after[2]=='pm' else 0))) if after else p['start']
        hi=min(12,p['end']) if 'before lunch' in q else p['end']
        if duration<15 or duration>240 or duration%15 or lo>=hi:return dict(kind='clarify',text='Choose 15–240 minutes in quarter-hour steps within working hours.')
        events=s['meetings'] if s.get('googleLive') else calendar_api.calendar_events(s)[0]
        candidates=[]
        for offset in range(min(7,(stop-start).days or 1)):
            data=insights.availability(events,(start+dt.timedelta(days=offset)).isoformat(),duration,lo,hi,p['buffer'],p['breakStart'],p['breakEnd'],p['weekdays'])
            if requested:
                candidates.extend(slot for slot in data['slots'] if slot['time'][11:16]==requested)
            else:
                candidates.extend(data['slots'][:3])
            if candidates:break
        if requested:
            stamp=candidates[0]['time'] if candidates else requested
            detail='is free in the recorded schedule' if candidates else 'has no matching slot in the recorded schedule'
            return dict(kind='calendar',text=f'{stamp} {detail} for {duration} minutes. Check external commitments first.',
                        availability=candidates[:1],hasCalendar=True)
        return dict(kind='calendar',text=f'{len(candidates[:3])} suggested {duration}-minute slots within recorded working hours. Refresh external commitments before confirming.',availability=candidates[:3],hasCalendar=True)
    if threaded and 'with ' not in q and re.search(r'\b(move|postpone|defer|reschedule) (?:my |the )?next (?:appointment|meeting|visit)\b',q):
        upcoming=sorted((e for e in s['meetings'] if not e.get('completed') and parse_iso(e['time'])>local_now()),key=lambda e:parse_iso(e['time']))
        if not upcoming or len(upcoming)>1 and upcoming[0]['time']==upcoming[1]['time']:return dict(kind='clarify',text='Choose one upcoming appointment in the calendar.')
        e=upcoming[0]
        if e.get('external') or e.get('googleId') or e.get('syncStatus'):return dict(kind='clarify',text='Review the linked event in Calendar.')
        m.slots=dict(time=parse_iso(e['time']).time(),move=True)
        return plans.plan(q,s,m,[c for c in s['clients'] if c['id']==e['client']],[e['site']],move=True)
    if threaded and re.search(r'^(?:please )?(?:complete|mark) (?:my |the )?(?:last |previous )?(?:meeting|appointment|visit)\b',q):
        outcomes=[v for v in ('Confirmed','Rejected','Continue meeting') if v.lower() in q]
        if len(outcomes)!=1 or re.search(r'\b(not|never|don.t)\b',q):return dict(kind='clarify',text='Specify exactly one outcome: Confirmed, Continue meeting or Rejected.')
        matches=[e for e in s['meetings'] if not e.get('completed') and not e.get('external') and parse_iso(e['time'])<=local_now()]
        names={c['id']:c['name'] for c in s['clients']}
        named=[k for k,v in names.items() if v.casefold() in q]
        if 'with ' in q and len(named)!=1:return dict(kind='clarify',text='Please identify one client by full name.')
        if named:matches=[e for e in matches if e['client'] in named]
        matches.sort(key=lambda e:parse_iso(e['time']),reverse=True)
        if not matches or len(matches)>1 and (not re.search(r'\b(last|previous)\b',q) or matches[0]['time']==matches[1]['time']):return dict(kind='clarify',text='Please select a specific past meeting awaiting an outcome.')
        event=matches[0]
        if event.get('syncStatus') or event.get('googleId'):return dict(kind='clarify',text='Complete synchronized appointments in Calendar.')
        token=uuid.uuid4().hex
        m.slots={}
        m.pending=dict(operation='complete',token=token,items=[event],outcome=outcomes[0],version=plans.snapshot(s),expiry=time.monotonic()+300)
        label={'Confirmed':'mark the property sold','Rejected':'reject this relationship','Continue meeting':'reserve the property'}[outcomes[0]]
        preview=dict(operation='complete',token=token,time=event['time'],items=[dict(event,name=names[event['client']],end=event.get('end') or insights.interval(event)[1].isoformat(timespec='minutes'))])
        return dict(kind='preview',text=f"Record {outcomes[0]} and {label}? Review before confirming.",preview=preview,clients=[event['client']],sites=[event['site']])
    if threaded and re.search(r'\bcancel\b',q) and re.search(r'\b(meeting|appointment|visit)\b',q):
        now=local_now();events=[e for e in s['meetings'] if not e.get('completed') and (start:=parse_iso(e.get('time'))) and start>now]
        named=[c for c in s['clients'] if c['name'].casefold() in q]
        if ('with ' in q and len(named)!=1) or re.search(r'\b(not|never|don.t)\b',q):return dict(kind='clarify',text='Please select a specific appointment. Nothing changed.')
        span=window(q)
        if span:events=[e for e in events if span.start<=parse_iso(e['time'])<span.stop]
        if named:events=[e for e in events if e['client'] in {c['id'] for c in named}]
        if 'just created' in q or 'that appointment' in q:events=[e for e in events if e['id'] in m.previous.get('events',[])]
        events.sort(key=lambda e:e['time'])
        if 'next' in q and events and (len(events)==1 or events[0]['time']!=events[1]['time']):events=events[:1]
        if len(events)!=1:return dict(kind='clarify',text='Select one upcoming meeting by client and date in Calendar before cancelling. Nothing changed.')
        event=events[0]
        if event.get('googleId') or event.get('external') or event.get('syncStatus'):return dict(kind='clarify',text='Open this synchronized event in Calendar to review its external cancellation. Nothing changed.')
        token=uuid.uuid4().hex
        m.pending=dict(token=token,operation='cancel',items=[event],version=plans.snapshot(s),expiry=time.monotonic()+300)
        name=next((c['name'] for c in s['clients'] if c['id']==event['client']),'Unknown client')
        preview=dict(token=token,operation='cancel',time=event['time'],items=[dict(event,name=name,end=event.get('end') or (parse_iso(event['time'])+dt.timedelta(hours=1)).isoformat(timespec='minutes'))])
        return dict(kind='preview',text='Review cancellation of this local appointment. Nothing has changed yet.',preview=preview,clients=[event['client']],sites=[event['site']])
