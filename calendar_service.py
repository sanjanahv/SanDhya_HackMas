"""Read-only calendar and analytics projections over a single CRM snapshot."""
from collections import Counter,defaultdict
import datetime as dt
import math,re
from app_clock import local_now
from nlp_time import parse_iso

def interval(event):
    start=parse_iso(event.get('time'))
    if not start:return None
    end=parse_iso(event.get('end')) or start+dt.timedelta(hours=24 if event.get('allDay') else 1)
    return (start,end) if end and end>start else None

def conflicts(events,start,end,skip=None,buffer=0):
    return [e['id'] for e in events if e.get('id')!=skip and not e.get('completed') and
            (span:=interval(e)) and start<span[1]+dt.timedelta(minutes=buffer) and span[0]-dt.timedelta(minutes=buffer)<end]

def outside_policy(span,p):
    start,end=span
    if start.weekday() not in p['weekdays'] or start<dt.datetime.combine(start.date(),dt.time())+dt.timedelta(hours=p['start']) or end>dt.datetime.combine(start.date(),dt.time())+dt.timedelta(hours=p['end']):return True
    if p.get('breakStart') and p.get('breakEnd'):
        a=dt.datetime.combine(start.date(),dt.time.fromisoformat(p['breakStart']));b=dt.datetime.combine(start.date(),dt.time.fromisoformat(p['breakEnd']))
        if start<b and a<end:return True
    return False

def availability(events,day,duration=60,start_hour=9,end_hour=18,buffer=0,break_start=None,break_end=None,weekdays=None):
    if not 15<=duration<=240 or duration%15:raise ValueError('Use a duration of 15–240 minutes in 15-minute steps')
    if not 0<=start_hour<end_hour<=24:raise ValueError('Invalid working hours')
    day=dt.date.fromisoformat(day)
    now=local_now();start=dt.datetime.combine(day,dt.time())+dt.timedelta(hours=start_hour)
    stop=dt.datetime.combine(day,dt.time())+dt.timedelta(hours=end_hour)
    slots=[]
    if weekdays is not None and day.weekday() not in weekdays:stop=start
    while start+dt.timedelta(minutes=duration)<=stop:
        end=start+dt.timedelta(minutes=duration)
        in_break=False
        if break_start and break_end:
            a=dt.datetime.combine(day,dt.time.fromisoformat(break_start));b=dt.datetime.combine(day,dt.time.fromisoformat(break_end))
            in_break=start<b and a<end
        if start>now and not in_break and not conflicts(events,start,end,buffer=buffer):slots.append(dict(time=start.isoformat(timespec='minutes'),end=end.isoformat(timespec='minutes')))
        start+=dt.timedelta(minutes=15)
    return dict(day=day.isoformat(),duration=duration,timezone='Asia/Kolkata',slots=slots[:48],
                workingHours=dict(start=start_hour,end=end_hour,buffer=buffer,breakStart=break_start,breakEnd=break_end),scope='Recorded local meetings; check external calendars before confirming',
                defaultDuration='Legacy timed meetings without an end reserve one hour; all-day events reserve their entire day')

def calendar_insights(s,day=None):
    now=local_now();day=dt.date.fromisoformat(day) if day else now.date()
    people={c['id']:c for c in s['clients']}
    items=sorted([e for e in s['meetings'] if (span:=interval(e)) and span[0].date()<=day<(span[1]-dt.timedelta(microseconds=1)).date()+dt.timedelta(days=1)],key=lambda e:e['time'])
    entries=[]
    for e in items:
        span=interval(e)
        overlapping=conflicts(s['meetings'],*span,skip=e['id']) if not e.get('completed') else []
        entries.append(dict(id=e['id'],title=e['title'],client=e.get('client',''),clientName=people.get(e.get('client'),{}).get('name','Unassigned'),
                            site=e.get('site',''),time=e['time'],end=e.get('end'),completed=bool(e.get('completed')),outcome=e.get('outcome'),conflicts=overlapping,
                            duration=int((span[1]-span[0]).total_seconds()/60) if e.get('end') else None,nextSteps=e.get('nextSteps'),followUp=e.get('followUp'),
                            summary=(e.get('notes') or '').strip()[:600],summarySource='Recorded notes; no inferred conversation transcript'))
    overdue=[dict(id=e['id'],title=e['title'],client=e.get('client',''),time=e['time'],site=e.get('site','')) for e in s['meetings'] if not e.get('completed') and (span:=interval(e)) and span[1]<now]
    soon=[dict(id=e['id'],title=e['title'],time=e['time'],client=e.get('client','')) for e in s['meetings'] if not e.get('completed') and (span:=interval(e)) and now<=span[0]<=now+dt.timedelta(minutes=30)]
    follow=[e for e in s['meetings'] if e.get('followUp') and e['followUp']<=day.isoformat() and e.get('outcome') not in ('Confirmed','Rejected')]
    upcoming=sorted((e for e in s['meetings'] if not e.get('completed') and interval(e) and interval(e)[0]>=now),key=lambda e:interval(e)[0])
    return dict(follow=follow,next=upcoming[0] if upcoming else None,day=day.isoformat(),timezone='Asia/Kolkata',entries=entries,overdue=overdue,upcomingReminders=soon,
                briefing=f'{len(entries)} recorded appointments for {day.isoformat()}; {sum(bool(e["conflicts"]) for e in entries)} with an overlap and {len(overdue)} past meetings awaiting an outcome.',
                source='Local records only. Reminders work while this workspace is open.')
