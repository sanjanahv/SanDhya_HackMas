"""Additional calendar reads and cancellation previews using Phase 2 sessions."""
import datetime as dt,re,time,uuid
import meeting_plans as plans
import calendar_service as insights
from app_clock import local_now
from nlp_time import window,parse_iso

def route(q,s,m,threaded):
    if (re.search(r'\bfree\b',q) and re.search(r'\b(time|slots?|calendar|tomorrow|today|week|friday|monday|tuesday|wednesday|thursday|saturday|sunday|lunch)\b',q)) or re.search(r'\b(available slots?|availability)\b',q):
        if re.search(r'\b(with|for client|for buyer)\b',q):return dict(kind='clarify',text='These are workspace availability slots. Please ask client-specific scheduling separately.')
        span=window(q);start=span.start.date() if span else local_now().date();stop=span.stop.date() if span else start+dt.timedelta(days=1)
        length=re.search(r'\b(\d+)\s*(?:minute|min|hour)',q);duration=int(length[1])*(60 if 'hour' in length[0] else 1) if length else 60
        after=re.search(r'\bafter (\d{1,2}) ?(am|pm)\b',q)
        import calendar_api
        p=calendar_api.policy()
        lo=max(p['start'],(int(after[1])%12+(12 if after[2]=='pm' else 0))) if after else p['start']
        hi=min(12,p['end']) if 'before lunch' in q else p['end']
        candidates=[]
        for offset in range(min(7,(stop-start).days or 1)):
            data=insights.availability(s['meetings'],(start+dt.timedelta(days=offset)).isoformat(),duration,lo,hi,p['buffer'],p['breakStart'],p['breakEnd'],p['weekdays'])
            candidates.extend(data['slots'][:3])
            if candidates:break
        return dict(kind='calendar',text=f'{len(candidates[:3])} suggested {duration}-minute slots within recorded working hours. Local records only; refresh external commitments before confirming.',availability=candidates[:3],hasCalendar=True)
    if threaded and re.search(r'\bcancel\b',q) and re.search(r'\b(meeting|appointment|visit)\b',q):
        now=local_now();events=[e for e in s['meetings'] if not e.get('completed') and (start:=parse_iso(e.get('time'))) and start>now]
        named=[c for c in s['clients'] if c['name'].casefold() in q]
        if named:events=[e for e in events if e['client'] in {c['id'] for c in named}]
        if 'just created' in q or 'that appointment' in q:events=[e for e in events if e['id'] in m.previous.get('events',[])]
        events.sort(key=lambda e:e['time'])
        if 'next' in q and events:events=events[:1]
        if len(events)!=1:return dict(kind='clarify',text='Select one upcoming meeting by client and date in Calendar before cancelling. Nothing changed.')
        event=events[0]
        if event.get('googleId') or event.get('external'):return dict(kind='clarify',text='Open this synchronized event in Calendar to review its external cancellation. Nothing changed.')
        token=uuid.uuid4().hex
        m.pending=dict(token=token,operation='cancel',items=[event],version=plans.snapshot(s),expiry=time.monotonic()+300)
        name=next((c['name'] for c in s['clients'] if c['id']==event['client']),'Unknown client')
        preview=dict(token=token,operation='cancel',time=event['time'],items=[dict(event,name=name,end=event.get('end') or (parse_iso(event['time'])+dt.timedelta(hours=1)).isoformat(timespec='minutes'))])
        return dict(kind='preview',text='Review cancellation of this local appointment. Nothing has changed yet.',preview=preview,clients=[event['client']],sites=[event['site']])
