"""Conservative, typed handling of constraints that must never be dropped."""
from dataclasses import dataclass, field
import datetime as dt
import re

@dataclass
class QueryPlan:
    operation: str
    entities: list[str] = field(default_factory=list)
    include: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    unresolved: list[str] = field(default_factory=list)

def reply(text, kind='records', **extra):
    return dict(text=text, kind=kind, **extra)

def constrained(q, s, answer, rank, ctx):
    """Return None only when the existing interpreter can retain the scope."""
    if re.search(r'\b(legal|registered owner|title deed|ownership history)\b', q):
        return reply('Legal ownership is not recorded. CRM assignments and sale confirmations are not legal title evidence.', 'unavailable')
    if 'project' in q and not s.get('projects') and 'meeting' not in q:
        return None  # project_answer reports the missing ledger before parsing dates
    if re.search(r'\b(?:photos?|photographs?|images?|pictures?|(?:plot|property|site)s? (?:with|where|opposite|containing)|show plots with)\b',q) and not re.search(r'\b(?:meeting|appointment|sales?|status)\b',q):
        return None
    if re.search(r'\b(free|availability|available slots?|free slots?)\b', q) and re.search(r'\b(calendar|time|slot|tomorrow|today|morning|afternoon|evening)\b', q):
        return reply('Availability needs verified event durations and working hours. Open the calendar to review a time.', 'clarify')
    if re.search(r'\b(between|since|before|after|quarter|year|past \d+|last (?:\d+|two|three|four|five|six|seven|eight|nine|ten) (?:days|weeks|months))\b', q) and not re.search(r'\b(photo|image|picture)\b',q):
        return reply('Please specify one calendar day, week or month. This date range is not supported yet.', 'clarify')
    if sum(word in q for word in ('tomorrow','yesterday','today')) > 1 or ('tomorrow' in q and 'day after tomorrow' in q and ' and ' in q):
        return reply('Please ask for one date at a time so no date is omitted.', 'clarify')
    ids=list(dict.fromkeys('BDA-'+str(int(n)).zfill(3) for n in re.findall(r'\bb ?d ?a ?0*(\d+)\b',q)))
    if len(ids)>1:
        remaining=re.sub(r'\bb ?d ?a ?0*\d+\b','',q).split()
        if set(remaining)-set('what is are the status of and or compare show me details size area for site sites plot plots property properties both please'.split()):
            return reply('I can compare property status and recorded area. Please separate the additional conditions.','clarify')
        if re.search(r'\b(meet|meeting|photo|image|sale|sold|not|except|without)\b',q):
            return reply('Please ask this combined property filter separately for each site.', 'clarify', sites=[i for i in ids if any(t['id']==i for t in s['sites'])])
        found=[t for t in s['sites'] if t['id'] in ids]
        missing=set(ids)-{t['id'] for t in found}
        if missing:return reply('Sites not found: '+', '.join(sorted(missing))+'.','unavailable')
        plan=QueryPlan('site comparison',entities=ids)
        return reply('; '.join(t['id']+' — '+t['status']+', '+str(t['record'])+' square metres' for t in found)+'.',sites=ids,plan=vars(plan),evidence=[dict(kind='sites',id=t['id']) for t in found])
    names=[c for c in s['clients'] if ' '+c['name'].casefold()+' ' in ' '+q+' ']
    if len(names)>1 and re.search(r'\b(phone|email|contact|status|compare)\b',q):
        if re.search(r'\b(not|except|without|meeting|sold|before|after)\b',q):
            return reply('Please separate the client comparisons from these additional filters.', 'clarify')
        contact=bool(re.search(r'\b(phone|email|contact)\b',q))
        return reply('; '.join(c['name']+' — '+(' · '.join((c.get('phone') or 'No phone',c.get('email') or 'No email')) if contact else c.get('stage','New')) for c in names)+'.',clients=[c['id'] for c in names])
    if re.search(r'\bclients?\b',q) and re.search(r'\b(no|without) meetings?\b',q):
        if re.search(r'\b(last|next|today|tomorrow|week|month|not|confirmed|rejected)\b',q):
            return reply('Ask for clients with no recorded meetings, or ask a separate dated meeting question.','clarify')
        booked={e.get('client') for e in s['meetings']}
        cs=[c for c in s['clients'] if c['id'] not in booked]
        return reply(f'{len(cs)} clients have no recorded meetings.',clients=[c['id'] for c in cs])
    stages={'confirmed':'Confirmed','rejected':'Rejected','reserved':'Continue meeting','enquiry':'Enquiry','closed':'Closed','new':'New','green':'Confirmed'}
    states={'available':'Available','reserved':'Reserved','sold':'Sold'}
    target='clients' if re.search(r'\b(clients|buyers|customers|leads)\b',q) else 'sites' if re.search(r'\b(plots|sites|properties|parcels)\b',q) else ''
    mapping=stages if target=='clients' else states
    tokens=[(m.start(),m.group(),mapping[m.group()]) for m in re.finditer(r'\b(?:'+'|'.join(mapping)+r')\b',q)] if target else []
    if tokens and (re.search(r'\b(not|except|without|or)\b',q) or 'green' in q):
        allowed=set('list show find me all which the who are is have has a an at stage status with of how many count total number matching clients buyers customers leads plots sites properties parcels not except without or and ones but please'.split())|set(mapping)
        if set(q.split())-allowed:
            return reply('I cannot safely combine that status filter with the additional condition. Please ask them separately.','clarify')
        if re.search(r'\b(meeting|week|month|today|tomorrow|kengeri|anjanapura|banashankari|smv)\b',q):
            return reply('Please separate status filtering from the additional date or location condition.','clarify')
        include=[];exclude=[]
        for pos,word,value in tokens:
            prefix=q[:pos]
            negative=bool(re.search(r'\b(not|except|without)(?: \w+){0,2} $',prefix))
            (exclude if negative else include).append(value)
        if ' and ' in q and len(set(include))>1 and ' or ' not in q:
            return reply('Do you mean either status? Use “or” to combine status groups.','clarify')
        plan=QueryPlan('filter '+target,include=include,exclude=exclude)
        key='stage' if target=='clients' else 'status'
        rows=[x for x in s[target] if (not include or x.get(key) in include) and x.get(key) not in exclude]
        return reply(f'{len(rows)} matching '+target+'.',**{target:[x['id'] for x in rows]},plan=vars(plan))
    if re.search(r'\b(status|stage)\b',q) and re.search(r'\b(and|also|plus)\b',q) and re.search(r'\b(meet|meeting|met|appointment)\b',q):
        if len(names)!=1:return reply('Give one full client name for the combined status and meeting question.','clarify')
        name=names[0]['name']
        first=answer('status of '+name,s,rank,{})
        past=bool(re.search(r'\b(last|did|met|previous|past)\b',q))
        second=answer(('last meeting with ' if past else 'next meeting with ')+name,s,rank,{})
        return {**second,'text':first['text']+' '+second['text'],'sites':first.get('sites',[])}
    if re.search(r'\b(schedule|book|arrange|create|reschedule|move)\b',q) and re.search(r'\b(meeting|visit|appointment|call)\b',q):
        from questions import period
        from app_clock import today
        try:span=period(q,today())
        except ValueError:span=None
        clock=re.search(r'\bat (\d{1,2})(?: (\d{2}))? ?(am|pm)?\b',q)
        if not span or not clock:return reply('Specify the client, date and time before a meeting can be drafted. Nothing changed.','clarify')
        if (clock[3] and not 1<=int(clock[1])<=12) or int(clock[1])>23 or int(clock[2] or 0)>59:
            return reply('Use a valid time, such as 7 pm or 19:00. Nothing changed.','clarify')
    if re.search(r'\b(not|except|without)\b',q) and not re.search(r'\b(photo|image|picture|sold|revenue|record)\b',q):
        return reply('I cannot safely apply that exclusion. Please specify a supported status filter.','clarify')
    return None
