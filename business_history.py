"""Historical rates, inventory coverage and conditional request projections."""
from collections import defaultdict,Counter
from datetime import date,timedelta
from statistics import mean
from nlp_time import parse_iso

def historical(r,sites,history,facts,as_of,start,end):
    # A client counts once per completion month, even after several meetings.
    cohorts=defaultdict(set)
    wins=defaultdict(set)
    for row in r['meetings']:
        if row['state']!='Completed':continue
        month=row['month']
        cohorts[month].add(row['client'])
        if row['outcome']=='Confirmed':wins[month].add(row['client'])
    r['conversion']=[dict(month=k,clients=len(c),confirmed=len(wins[k]),percent=round(100*len(wins[k])/len(c),1)) for k,c in sorted(cohorts.items())]
    # Count a start only when observed, never use the date of first import.
    starts=defaultdict(list)
    for key,t in sites.items():
        value=facts.get(key,{}).get('listed') or t.get('listedAt')
        if value and (stamp:=parse_iso(value)):starts[key].append(stamp.date())
    sales=defaultdict(list)
    for kind,key,before,after,at in history:
        if kind!='sites' or key not in sites:continue
        if before and before.get('status')!='Available' and after.get('status')=='Available':
            starts[key].append(parse_iso(at).date())
        if after.get('status')=='Sold' and after.get('soldAt'):
            sales[key].append(parse_iso(after['soldAt']).date())
    durations=[]
    for row in r['sales']:
        key=row['id'];day=date.fromisoformat(row['date'])
        previous=max((d for d in sales[key] if d<day),default=date.min)
        valid=[d for d in starts[key] if previous<d<=day]
        row['daysOnMarket']=(day-max(valid)).days if valid else None
        if valid:durations.append(row['daysOnMarket'])
    r['metrics']['Mean days to sale']=round(mean(durations),1) if durations else None
    r['metrics']['Sales with recorded start']=len(durations)
    # Only explicitly verified features count toward supply.
    candidates=defaultdict(list)
    for t in r['inventory']:
        if t['status']=='Available':candidates[t['location']].append(t['id'])
    demand=Counter()
    months=defaultdict(Counter)
    for row in r['demand']:
        for feature in row['features'].split(', '):
            key=row['location'],feature
            demand[key]+=row['requests']
            months[key][row['day'][:7]]+=row['requests']
    cutoff=min(as_of,end+timedelta(days=1) if end and end<as_of else as_of).replace(day=1)
    periods=[]
    for i in range(3):
        if cutoff==date.min:break
        cutoff=(cutoff-timedelta(days=1)).replace(day=1)
        periods.append(cutoff.strftime('%Y-%m'))
    r['forecastMonths']=periods[::-1]
    r['supply']=[]
    for (place,tag),count in demand.most_common():
        pool=candidates[place]
        known=[facts[k] for k in pool if k in facts and facts[k].get('reviewed')]
        matches=sum(tag in t['features'] for t in known)
        samples=[months[place,tag][m] for m in periods]
        estimate=round(mean(samples),1) if len(samples)==3 and all(samples) and (not start or start<=cutoff) else None
        r['supply'].append(dict(location=place,feature=tag,requests=count,available=len(pool),reviewed=len(known),matches=matches,
            gap='No verified match' if not matches and len(pool)==len(known) else 'Incomplete coverage' if not matches else 'Match recorded',
            projected=estimate))
    r['coverage']+=' Monthly conversion counts unique clients with a confirmed outcome among clients with completed meetings grouped by scheduled month. Days to sale start at the latest documented listing or return to Available. Demand gaps compare requests with available properties in the selected inventory. Next-month estimates average three prior full months with positive counts in each. Missing data is excluded.'
    return r
