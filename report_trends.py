"""Period comparisons and anonymous, explicitly logged requests."""
from collections import Counter
from datetime import timedelta
from itertools import combinations
from statistics import mean
from app_clock import local_now
from nlp_time import parse_iso
from calendar_service import conflicts,interval

FEATURES=('Corner site','School nearby','Main road','Large plot','Compound wall','Trees','Nearby construction','Public transport','Park nearby','Low traffic')

def enrich(r,s,history,requests,start,end,location,status,stage,outcome):
    now=local_now()
    selected={x['id'] for x in r['inventory']}
    meetings={x['id']:x for x in r['meetings']}
    raw=[e for e in s['meetings'] if e['id'] in meetings]
    def inside(day):
        return (not start or day>=start) and (not end or day<=end)
    metrics=r['metrics']
    lengths=[(interval(e)[1]-interval(e)[0]).total_seconds()/60 for e in raw if e.get('end') and interval(e)]
    metrics.update({
        'Mean recorded duration (min)':round(mean(lengths),1) if lengths else None,
        'Without active clients':sum(not x['active'] for x in r['inventory']),
        'With photographs':sum(bool(x['photos']) for x in r['inventory']),
        'Clients with multiple active sites':sum(x['active']>1 for x in r['clients']),
        'No active property':sum(not x['active'] for x in r['clients']),
        'Overdue follow-ups':sum(bool(e.get('followUp') and e['followUp']<now.date().isoformat() and e.get('outcome') not in ('Confirmed','Rejected')) for e in raw),
        'Overlapping appointments':sum(bool(conflicts(raw,*interval(e),skip=e['id'])) for e in raw if interval(e) and not e.get('completed')),
    })
    for e in raw:
        t=parse_iso(e['time'])
        meetings[e['id']].update(day=t.date().isoformat(),week=t.strftime('%G-W%V'),month=t.strftime('%Y-%m'))
    for t in r['inventory']:
        area=t['area']
        t['areaBand']=('Unknown' if not isinstance(area,(int,float)) else '< 1200' if area<1200 else '1200–2399' if area<2400 else '2400+')
    charts=r['charts']
    charts.update({'Area':Counter(t['areaBand'] for t in r['inventory']),
        'Sales location':Counter(t['location'] for t in r['sales'])})
    for title,key in [('Meeting day','day'),('Meeting week','week'),('Meeting month','month'),('By client','client'),('By property','site'),('Outcome','outcome')]:
        charts[title]=Counter(e[key] or 'Unrecorded' for e in meetings.values())
    changes=Counter()
    for kind,key,old,new,at in history:
        if kind=='sites' and key in selected and old.get('status')!=new.get('status') and inside(parse_iso(at).date()):
            changes[parse_iso(at).strftime('%Y-%m')]+=1
    r['inventoryChanges']=changes
    r['features']=FEATURES
    r['demand']=[]
    for day,place,tags,n in requests:
        if (location and place!=location) or not inside(day):continue
        r['demand'].append(dict(day=day.isoformat(),location=place,features=', '.join(tags),requests=n))
    demand=Counter();pairs=Counter();trend=Counter();areas=Counter()
    for row in r['demand']:
        tags=row['features'].split(', ');n=row['requests']
        for tag in tags:demand[tag]+=n
        for pair in combinations(tags,2):pairs[' + '.join(pair)]+=n
        trend[row['day'][:7]]+=n
        areas[row['location']]+=n
    r['requests']={'Features':demand,'Combinations':pairs,'Request month':trend,'Requested location':areas}
    r['comparison']={}
    if start and end and (end-start).days<start.toordinal()-1:
        from business_metrics import report
        prev_start=start-(end-start)-timedelta(days=1)
        prev_end=start-timedelta(days=1)
        prior=report(s,history,prev_start,prev_end,location,status,stage,outcome)
        r['previous']=f'{prev_start} – {prev_end}'
        for name,measure in [('Dated sales',lambda x:len(x['sales'])),('Meetings',lambda x:len(x['meetings'])),('Completed',lambda x:sum(m['state']=='Completed' for m in x['meetings']))]:
            a,b=measure(r),measure(prior)
            r['comparison'][name]=dict(current=a,previous=b,delta=a-b,growth=round(100*(a-b)/b,1) if b else None)
    r['summary']+=f" {metrics['Overdue follow-ups']} overdue follow-ups among selected appointments. {sum(changes.values())} recorded inventory status changes. {sum(trend.values())} logged requests."
    r['coverage']=r['coverage'].replace('No verified revenue or preference history available.','Revenue, acquisition dates and time to sale require verified records. Requests are voluntary counts filtered only by date and location. No conversation text, identities or inferred photo preferences are stored.')
    return r

