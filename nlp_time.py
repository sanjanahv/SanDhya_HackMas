"""Bounded local civil-time parsing. Intervals are half open in Bengaluru."""
from __future__ import annotations
import calendar
from dataclasses import dataclass
import datetime as dt
import re
from app_clock import IST, local_now

DAY=dt.timedelta(days=1)
MONTHS={m.casefold():i for i,m in enumerate(calendar.month_name) if i}
WEEK={d.casefold():i for i,d in enumerate(calendar.day_name)}
MONTH='|'.join(MONTHS)
DATE=rf'(?:\d{{4}}-\d{{2}}-\d{{2}}|(?:{MONTH}) \d{{1,2}}(?: \d{{4}})?|\d{{1,2}} (?:{MONTH})(?: \d{{4}})?)'

@dataclass(frozen=True)
class Span:
    start: dt.datetime
    stop: dt.datetime

    def contains(self, stamp):
        value=parse_iso(stamp)
        return value is not None and self.start<=value<self.stop

    def caption(self):
        if self.stop-self.start==DAY and not self.start.time().hour:
            return str(self.start.date())
        return self.start.isoformat(' ',timespec='minutes')+' to '+self.stop.isoformat(' ',timespec='minutes')+' (exclusive)'

def parse_iso(value):
    try:
        x=dt.datetime.fromisoformat(value)
        return x.astimezone(IST).replace(tzinfo=None) if x.tzinfo else x
    except (ValueError,TypeError):
        return None

def offset(month,delta):
    year,index=divmod(month.year*12+month.month-1+delta,12)
    return month.replace(year=year,month=index+1,day=1)

def explicit(s,year):
    if '-' in s:
        return dt.datetime.fromisoformat(s)
    parts=s.split()
    month=next(MONTHS[w] for w in parts if w in MONTHS)
    numbers=[int(w) for w in parts if w.isdigit()]
    return dt.datetime(numbers[1] if len(numbers)>1 else year,month,numbers[0])

def window(q:str,now=None) -> Span|None:
    now=now or local_now()
    day=now.replace(hour=0,minute=0,second=0,microsecond=0)
    week=day-DAY*day.weekday()
    month=day.replace(day=1)
    m=re.search(rf'\b(?:between|from) ({DATE}) (?:and|to|through) ({DATE})\b',q)
    if m:
        a=explicit(m[1],day.year)
        b=explicit(m[2],a.year)
        if b<a:
            if b.month<a.month and not re.search(r'\d{4}',m[2]):
                b=b.replace(year=a.year+1)
            else:raise ValueError('Reversed range')
        return Span(a,b+DAY)
    if re.search(r'\bbetween\b',q):raise ValueError('Incomplete range')
    m=re.search(rf'\bsince ({DATE})\b',q)
    if m:
        start=explicit(m[1],day.year)
        if start>now:raise ValueError('Future date')
        return Span(start,now+dt.timedelta(microseconds=1))
    m=re.search(rf'\b(?:in|during|for) ({MONTH})(?: (\d{{4}}))?\b',q)
    if m:
        start=month.replace(year=int(m[2] or day.year),month=MONTHS[m[1]])
        return Span(start,offset(start,1))
    m=re.search(rf'\bsince ({MONTH})(?: (\d{{4}}))?\b',q)
    if m:
        n=MONTHS[m[1]]
        start=month.replace(year=int(m[2] or day.year-(n>day.month)),month=n)
        if start>now:raise ValueError('Future date')
        return Span(start,now+dt.timedelta(microseconds=1))
    m=re.search(rf'\b({DATE})\b',q)
    if m:
        start=explicit(m[1],day.year)
        if re.search(r'\b(?:after|before|until|from) $',q[:m.start()]):raise ValueError('Incomplete range')
        return Span(start,start+DAY)
    m=re.search(r'\b(last|past|next|in the last|for)\s+(\d+)\s+(hours?|days?|weeks?)\b',q)
    if m:
        n=int(m[2])
        if not 1<=n<=3660:raise ValueError('Invalid duration')
        length=dt.timedelta(hours=n) if m[3].startswith('hour') else DAY*n*(7 if 'week' in m[3] else 1)
        return Span(now,now+length) if m[1]=='next' else Span(now-length,now+dt.timedelta(microseconds=1))
    m=re.search(r'\b(\d+) (days?|weeks?) ago\b',q)
    if m:
        start=day-DAY*int(m[1]) if 'day' in m[2] else week-DAY*(7*int(m[1]))
        return Span(start,start+(DAY if 'day' in m[2] else 7*DAY))
    m=re.search(r'\b(this|previous|last|next|coming) (weekend|week|month|quarter|financial year)\b',q)
    if m:
        n={'this':0,'previous':-1,'last':-1,'next':1,'coming':1}[m[1]]
        if 'week' in m[2]:
            start=week+DAY*7*n
            return Span(start+(5*DAY if m[2]=='weekend' else DAY*0),start+DAY*7)
        length={'month':1,'quarter':3,'financial year':12}[m[2]]
        base=4 if length==12 else 1
        start=offset(month,n*length-(day.month-base)%length)
        return Span(start,offset(start,length))
    if 'weekend' in q:return Span(week+5*DAY,week+7*DAY)
    if 'last working day' in q:
        start=day-DAY
        while start.weekday()>4:start-=DAY
        return Span(start,start+DAY)
    m=re.search(r'\b(?:(previous|last|coming|next|this) )?('+'|'.join(WEEK)+r')\b',q)
    if m:
        delta=(WEEK[m[2]]-day.weekday())%7
        if m[1] in ('last','previous'):delta-=7
        elif not delta and m[1] in ('coming','next'):delta=7
        start=day+DAY*delta
        return Span(start,start+DAY)
    for tag,n in [('day after tomorrow',2),('day before yesterday',-2),('yesterday',-1),('today',0),('tomorrow',1)]:
        if tag in q:return Span(day+n*DAY,day+(n+1)*DAY)
    return None

def clock(q):
    match=re.search(r'\b(?:at|after|before|to|from)\s+(\d{1,2})(?::(\d\d))?\s*(am|pm)?\b',q)
    if not match or re.match(r' (?:days?|weeks?|months?|hours?)\b',q[match.end():]):return None
    h,m=int(match[1]),int(match[2] or 0)
    if match[3]:
        if not 1<=h<=12:raise ValueError('Invalid clock')
        h=h%12+12*(match[3]=='pm')
    elif 1<=h<=12 and not match[2]:
        raise ValueError('Specify am or pm')
    return dt.time(h,m)
