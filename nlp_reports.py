"""Typed bounded operations over a single validated CRM snapshot."""
from __future__ import annotations
from collections import Counter
import datetime as dt
import re
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from app_clock import local_now
from nlp_time import window,parse_iso,clock,MONTH

class ReadPlan(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True, frozen=True)
    domain:Literal['clients','sites','meetings','sales']
    scope:list[str]=Field(default_factory=list,max_length=500)
    expression:str=Field(default='',max_length=450)
    order:Literal['area','interest','time','none']='none'
    limit:int=Field(default=500,ge=1,le=500)

def reply(text,kind='records',**data):
    return dict(text=text,kind=kind,**data)

def active(site):
    return {k for k,v in site['interests'].items() if v in ('Enquiry','Continue meeting','Confirmed')}

def filtered(rows,plan):
    """Recursive descent. Unconsumed words reject the entire filter."""
    tokens=re.findall(r'[()]|\w+',plan.expression)
    if not tokens:return rows[:plan.limit]
    if len(tokens)>64:raise ValueError('Filter too long')
    universe={r['id'] for r in rows}
    position=0
    def peek():return tokens[position] if position<len(tokens) else ''
    def take():
        nonlocal position
        t=peek()
        position+=1
        return t
    def atom():
        t=take()
        if t=='not':return universe-atom()
        if t=='(':
            values=union()
            if take()!=')':raise ValueError('Unclosed group')
            return values
        if t not in ('available','sold','reserved','confirmed','rejected','enquiry','closed','new'):
            raise ValueError('Unknown status')
        def matches(row):
            if plan.domain=='sites' and t not in ('sold','reserved','available'):raise ValueError()
            if plan.domain=='clients' and t in ('sold','available'):raise ValueError()
            return row.get('stage',row.get('status'))==('Continue meeting' if t=='reserved' and plan.domain=='clients' else t.title())
        return {r['id'] for r in rows if matches(r)}
    def intersect():
        values=atom()
        while peek()=='and':
            take()
            values &= atom()
        return values
    def union():
        values=intersect()
        while peek()=='or':
            take()
            values |= intersect()
        return values
    ids=union()
    if position!=len(tokens):raise ValueError('Trailing condition')
    return [r for r in rows if r['id'] in ids][:plan.limit]

def comparison(s,ids,q):
    lookup={t['id']:t for t in s['sites']}
    ids=list(dict.fromkeys(ids))
    if len(ids)<2 or len(ids)>6 or any(k not in lookup for k in ids):
        return reply('Choose two to six recorded properties.','clarify')
    rows=[]
    for k in ids:
        site=lookup[k]
        pics=[p for p in s['photos'] if k in p.get('sites',[p['site']])]
        hints=list(dict.fromkeys(h['label'] for p in pics for h in p.get('features',{}).get('hints',[])))
        rows.append(dict(id=k,location=site.get('name'),area=site.get('record'),
                         status=site['status'],interested=len(active(site)),
                         meetings=sum(e.get('site')==k for e in s['meetings']),
                         photos=[p['id'] for p in pics[:3]],visual=hints[:6]))
    if re.search(r'\b(price|cheaper|expensive|cost|amenities|dimensions|road access|width)\b',q):
        return reply('No verified prices, dimensions, road accessibility rating or amenities are recorded.','unavailable',
                     sites=ids,comparison=rows)
    text='Comparison of '+str(len(rows))+' properties. Locations are recorded layout labels. Visual clues are estimates.'
    if re.search(r'\b(larger|bigger|largest|more interested)\b',q):
        field='interested' if 'interested' in q else 'area'
        top=max(float(row[field]) for row in rows)
        text='Highest recorded '+field+': '+', '.join(row['id'] for row in rows if float(row[field])==top)+'.'
    elif 'available' in q:
        text='Available: '+(', '.join(row['id'] for row in rows if row['status']=='Available') or 'none')+'.'
    return reply(text,sites=ids,comparison=rows)

def status_filter(q,s):
    domain='clients' if re.search(r'\b(clients|buyers|customers|leads)\b',q) else 'sites'
    status=r'\b(confirmed|reserved|rejected|available|sold|new|closed|enquiry)\b'
    if not re.search(status,q) or not re.search(r'\b(or|and|not|except|without)\b|\(',q):return
    if re.search(r'\b(meetings?|appointments?|recently|week|month|day|confirmed purchase)\b',q):return
    phrase=re.sub(r'\b(show|give|find|display|list|me|the|only|ones?|who|which|all|properties|sites|clients|plots|buyers|customers|are|that|with|a|status|stage|of|at|have|how|many|count|total|number|please|parcels|is)\b',' ',q)
    phrase=re.sub(r'\b(?:except|without)\b',' not ',phrase).strip()
    phrase=re.sub(r'\b(available|sold|reserved|confirmed|rejected|enquiry|new|closed)\s+not\b',r'\1 and not',phrase)
    plan=ReadPlan(domain=domain,expression=phrase)
    try:rows=filtered(s[domain],plan)
    except ValueError:return reply('I could not apply all the filters. Specify a status or separate the conditions.','clarify')
    return reply(f'{len(rows)} matching {domain}.',**{domain:[r['id'] for r in rows]},plan=plan.model_dump())

def split_windows(q):
    if not re.search(r'\b(compare|compared|versus|vs|than)\b',q):return []
    spans=[window(x) for x in re.findall(r'\b(?:this|last|previous|next) (?:week|month|quarter|financial year)\b',q)]
    return spans if len(spans)==2 else []

def periods(spans,rows,key,noun):
    counts=[dict(label=w.caption(),count=sum(w.contains(row.get(key)) for row in rows)) for w in spans]
    return reply(f"{counts[0]['count']} versus {counts[1]['count']} {noun}. Difference {counts[0]['count']-counts[1]['count']:+d}.",
                 periods=counts)

def calendar(q,s,clients,sites,span):
    now=local_now()
    if re.search(r'\b(missed|attendance|no show)\b',q):
        return reply('Attendance and missed appointments are not recorded.','unavailable')
    if re.search(r'\b(free|available slots?|availability)\b',q):
        return reply('I cannot verify availability across all calendars. Check the recorded appointments.','clarify')
    if re.search(r'\b(cancelled|canceled|cancellations?)\b',q):
        changes=[x for x in s['calendarChanges'] if x['action'] in ('Deleted','Cancelled')
                 and (not span or span.contains(x['at'])) and (not clients or x['client'] in clients)]
        return reply(f'{len(changes)} recorded cancellations or deletions. Only retained changes are included.','changes',changes=changes[:50])
    events=[e for e in s['meetings'] if (not clients or e.get('client') in clients)
            and (not sites or e.get('site') in sites) and parse_iso(e.get('time'))]
    completed=bool(re.search(r'\b(completed|complete|finished|finish|met|did we meet|attended)\b',q))
    pending=bool(re.search(r'\b(pending|awaiting)\b',q))
    past=bool(re.search(r'\b(previous|last) (?:meeting|visit|appointment)|\b(?:met|did we meet)\b',q))
    follow=bool(re.search(r'\bfollow[ -]?ups?\b',q))
    if follow:events=[e for e in events if re.search(r'follow[ -]?up',e['title'],re.I)]
    if completed:events=[e for e in events if parse_iso(e.get('completed'))]
    if pending:events=[e for e in events if not e.get('completed') and parse_iso(e['time'])<now]
    if past and not span:events=[e for e in events if parse_iso(e['time'])<now]
    if re.search(r'\b(upcoming|future|next (?:meeting|appointment))\b',q):
        events=[e for e in events if not e.get('completed') and parse_iso(e['time'])>=now]
    key='completed' if completed else 'time'
    spans=split_windows(q)
    if spans:
        result=periods(spans,events,key,'meetings')
        result['events']=[e for e in events if any(w.contains(e[key]) for w in spans)][:50]
        return result
    if span:events=[e for e in events if span.contains(e[key])]
    if 'before lunch' in q:events=[e for e in events if parse_iso(e['time']).hour<13]
    elif re.search(r'\b(after|before|at) \d{1,2}(?::\d{2}|\s*(?:am|pm))\b',q):
        hour=clock(q)
        if hour is None:raise ValueError()
        events=[e for e in events if (parse_iso(e['time']).time()>hour if 'after' in q else
                parse_iso(e['time']).time()<hour if 'before' in q else parse_iso(e['time']).time()==hour)]
    events.sort(key=lambda e:parse_iso(e[key]),reverse=past)
    if re.search(r'\b(?:next|last|previous) (meeting|appointment|visit)\b',q):events=events[:1]
    who={c['id']:c['name'] for c in s['clients']}
    noun=('completed ' if completed else 'pending ' if pending else '')+('follow-up' if follow else 'meeting')
    text=f"{len(events)} {noun}"+('s' if len(events)!=1 else '')+'.'
    if events:
        first=events[0]
        text+=' '+who.get(first.get('client'),'Calendar entry')+' · '+first['title']+' · '+first[key]+'.'
    return reply(text,'calendar',events=[dict(e,phase='Completed' if e.get('completed') else
        'Scheduled' if parse_iso(e['time'])>=now else 'Awaiting outcome') for e in events[:50]],
        total=len(events),clients=list(dict.fromkeys(e['client'] for e in events if e.get('client') in who))[:50] or clients,
        sites=list(dict.fromkeys(e['site'] for e in events if e.get('site')))[:50] or sites)

def parcel_calendar(q,s):
    # Check the entire clause, including any requested location, before joining.
    match=re.fullmatch(r'(?:(?:show|list|find|count|all|me|which|give|how many|the) )*'
        r'(?:(available|sold|reserved) )?(?:properties|plots?|sites?|property) (?:with|having|that have) '
        r'(less than|more than|at least|at most|fewer than|over|under) (\d+) '
        r'(?:visits?|appointments?|meetings?)(?: in (.+))?',q)
    if not match:return reply('Please separate the meeting count from the other property filters.','clarify')
    status,op,n,location=match.groups()
    if location and location not in {r['name'].casefold() for r in s['sites']}:
        return reply('Provide an exact recorded layout name or omit the location.','clarify')
    n=int(n)
    counts=Counter(e.get('site') for e in s['meetings'])
    result=[]
    for site in s['sites']:
        if status and site['status'].lower()!=status:continue
        if location and site['name'].casefold()!=location:continue
        value=counts[site['id']]
        if {'less than':value<n,'fewer than':value<n,'under':value<n,'over':value>n,
            'more than':value>n,'at least':value>=n,'at most':value<=n}[op]:
            result.append(site['id'])
    return reply(f'{len(result)} matching properties. Counts include all linked meeting records.',sites=result)

def report(q,s,span,scope=None):
    has=lambda regex:bool(re.search(r'\b(?:'+regex+r')\b',q))
    now=local_now()
    people=s['clients']
    sites=s['sites']
    events=s['meetings']
    if has('price|valuation|expensive|cost|costing|worth|cheapest|rent|mortgage|tax|weather|legal|owner|ownership'):
        return reply('This field is unavailable in the verified records.','unavailable')
    if has('never (?:been )?(?:assigned|confirmed)|previously interested|ever been assigned'):
        return reply('The retained history cannot establish a lifetime assignment or confirmation record.','unavailable')
    if has('reserved') and has('recently|recent|latest|last'):
        changes=[r for r in s.get('activity',[]) if r['kind']=='sites' and r['after'].get('status')=='Reserved'
                 and r['before'].get('status')!='Reserved']
        if changes:return reply('Latest recorded reservation change: '+changes[0]['at'],sites=[changes[0]['id']])
        return reply('No dated reservation transition is available.','unavailable')
    if has('photographed|photographs?|photos?') and has('no assigned|unassigned|last sold|latest sold'):
        keys={k for p in s['photos'] for k in p.get('sites',[p['site']])}
        rows=[t for t in sites if t['id'] in keys]
        if has('sold'):
            rows=[t for t in rows if t['status']=='Sold' and parse_iso(t.get('soldAt'))]
            rows=sorted(rows,key=lambda t:parse_iso(t['soldAt']),reverse=True)[:1]
        else:rows=[t for t in rows if not t.get('client')]
        return reply(f'{len(rows)} linked properties. Undated sales cannot establish chronology.',sites=[r['id'] for r in rows])
    if has('clients?|buyers?|people|customers?|who') and has('not been contacted|not contacted|no contact|have not had|no (?:future|upcoming|scheduled)|no meetings|without (?:upcoming |scheduled |future )?(?:meetings|appointments|visits)|more than|at least|fewer than|multiple|interested in properties|remain interested|names? contain|waiting longest|attended|rejected .*interested|had .*meeting'):
        if has('or|phone|address|email|price|cost|location|revenue|with photos?|near|except|excluding|group by'):
            return reply('The additional relationship filter is unsupported. Please separate the conditions.','clarify')
        if has('not been contacted|no contact|have not had') and has(r'\d+') and not span:
            return reply('Please specify a time window for this filter.','clarify')
        if scope is not None:people=[c for c in people if c['id'] in scope]
        part=re.search(r'\bnames? (?:contain|contains|include|includes) (.+)',q)
        bound=re.search(r'\b(more than|at least|fewer than) (\d+) meetings?',q)
        if has('more than|at least|fewer than') and not bound:
            return reply('Choose a numeric meeting count.','clarify')
        contact=has('contacted|no contact')
        found=[]
        for c in people:
            k=c['id']
            ev=[e for e in events if e.get('client')==k]
            links={t['id']:t['interests'][k] for t in sites if k in t['interests']}
            open_ids={i for i,v in links.items() if v in ('Continue meeting','Enquiry')}
            completed=[e for e in ev if parse_iso(e.get('completed')) and (not span or span.contains(e['completed']))]
            if has('confirmed') and not has('not confirmed|no confirmed|have not confirmed|without') and 'Confirmed' not in links.values():continue
            if part and part[1].casefold() not in c['name'].casefold():continue
            if has('interested|multiple') and len(open_ids)<(2 if has('multiple') else 1):continue
            if has('rejected') and 'Rejected' not in links.values():continue
            if has('not confirmed|no confirmed|have not confirmed') and 'Confirmed' in links.values():continue
            if has('(?:no|without) (future|upcoming|scheduled)') and any(not e.get('completed') and parse_iso(e['time'])>=now for e in ev):continue
            if has('no meetings|without (?:meetings|appointments|visits)'):
                if span and any(span.contains(e['time']) for e in ev):continue
                if not span and ev:continue
            if (contact or has('have not had')) and completed:continue
            if has('attended|had a meeting') and not has('have not had') and not completed:continue
            if bound:
                n=int(bound[2])
                total=sum(not span or span.contains(e['time']) for e in ev)
                if not {'more than':total>n,'at least':total>=n,'fewer than':total<n}[bound[1]]:continue
            if has('waiting longest'):
                dates=[e['completed'] for e in completed if e.get('outcome')=='Continue meeting']
                if not dates or any(parse_iso(e['time'])>=now for e in ev):continue
                found.append((max(dates),k))
            else:found.append(('',k))
        if has('waiting longest'):found=sorted(found)[:1]
        note=' Only recorded meeting completions are known. Attendance and other contact are unverified.' if contact or has('attended|have not had') else ''
        return reply(f'{len(found)} matching clients.'+note,clients=[k for _,k in found])
    if has('properties|plots?|sites?|property|parcels') and not has('price|cost|costing|worth|clients?|meetings?|buyers?|photos?'):
        q=re.sub(r'\b(?:bigger than|larger than|greater than|more than|above) (\d+)',r'over \1',q)
        q=re.sub(r'\b(?:smaller than|less than|below) (\d+)',r'under \1',q)
    if has('properties|plots?|sites?|property|parcels') and has('largest|biggest|smallest|ordered by area|sort by area|most interested|highest number|most enquiries|rank|over \\d+|under \\d+|group by|grouped by'):
        if span or has('price|cost|worth|near|location|road|gate|wall|tree|in .+|amenities|or|buyers?|without|meetings?|photographs?|photos?') or len(re.findall(r'\b(?:available|sold|reserved)\b',q))>1:
            return reply('Separate the location, visual or pricing constraint from the ranking.','clarify')
        rows=[t for t in sites if scope is None or t['id'] in scope]
        if has('rank') and not has('area|interest|interested|enquiries'):
            return reply('Choose area or linked client interest for the ranking.','clarify')
        status=re.search(r'\b(available|sold|reserved)\b',q)
        if status:
            neg=has('except|not|excluding')
            rows=[t for t in rows if (t['status'].lower()==status[1])!=neg]
        if has('group by|grouped by'):
            if not has('status|availability'):return reply('Choose grouping by status.','clarify')
            return reply(', '.join(f'{k}: {v}' for k,v in Counter(t['status'] for t in rows).items()),sites=[t['id'] for t in rows])
        interest=has('interested|enquiries|enquiry')
        value=lambda t:len(active(t)) if interest else float(t['record'])
        bound=re.search(r'\b(over|under) (\d+)',q)
        if bound:rows=[r for r in rows if (value(r)>int(bound[2]) if bound[1]=='over' else value(r)<int(bound[2]))]
        rows.sort(key=value,reverse=not has('smallest|ascending'))
        limit=re.search(r'\b(\d+) (?:most|largest|smallest|biggest)',q)
        count=int(limit[1]) if limit else 1 if has('largest|smallest|biggest|highest|most') else 500
        plan=ReadPlan(domain='sites',order='interest' if interest else 'area',limit=count)
        rows=rows[:plan.limit]
        return reply(f'{len(rows)} '+('property' if len(rows)==1 else 'properties')+'. '+' · '.join(str(t['id'])+' '+str(value(t))+(' linked clients' if interest else ' m²') for t in rows[:6]),
                     sites=[t['id'] for t in rows],plan=plan.model_dump())
    if has('recently confirmed|recent confirmations|latest confirmations') and has(r'\d+'):
        count=re.search(r'\b(\d+)\b',q)
        ordered=sorted([e for e in events if e.get('outcome')=='Confirmed' and parse_iso(e.get('completed'))],
                       key=lambda e:parse_iso(e['completed']),reverse=True)
        ids=list(dict.fromkeys(e['client'] for e in ordered))[:min(50,int(count[1]))]
        return reply(f'{len(ids)} clients by dated confirmation.',clients=ids)
    if has('sold|sell|sales?') and (split_windows(q) or (span and has('sell|sold') and has('how many|count|number')) or has('since|between|quarter|financial year|last \\d+ days|previous month')):
        if has('clients?|buyers?|price|how much|location|except|not|near|without|or|meetings?|with photos?') or (has('in') and not re.search(r'\bin (?:the )?(?:last|past|this|next|'+MONTH+r')\b',q)):return reply('Separate the additional sales filter.','clarify')
        rows=[t for t in sites if t['status']=='Sold']
        spans=split_windows(q)
        if not spans and not span:return reply('Choose a supported reporting interval.','clarify')
        if spans:
            result=periods(spans,rows,'soldAt','recorded sales')
            result['sites']=[r['id'] for r in rows if any(w.contains(r.get('soldAt')) for w in spans)]
        else:
            ids=[t['id'] for t in rows if span.contains(t.get('soldAt'))]
            result=reply(f'{len(ids)} dated sales.',sites=ids,salesCount=len(ids))
        missing=sum(parse_iso(row.get('soldAt')) is None for row in rows)
        result['text']+=' Counts use explicit sale dates on current sold records.'
        if missing:result['text']+=f' {missing} undated sales excluded. Meeting dates are separate.'
        result['undated']=missing
        return result
    if has('clients|sites|plots|properties|parcels') and not has('photo|photos|images|visible|gate|tree|wall'):
        return status_filter(q,s)
