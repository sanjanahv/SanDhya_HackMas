"""Current cohorts and dated activity are intentionally separate."""
from collections import Counter
from datetime import date,timedelta
from app_clock import local_now
from nlp_time import parse_iso

def report(s,history,start=None,end=None,location='',status='',stage='',outcome=''):
    now=local_now()
    def within(day):
        return bool(day and (not start or day>=start) and (not end or day<=end))
    clients={c['id']:c for c in s['clients'] if not stage or c.get('stage')==stage}
    sites={t['id']:t for t in s['sites'] if (not location or t['name']==location) and (not status or t['status']==status) and (not stage or set(t.get('interests',{}))&clients.keys())}
    links=Counter()
    photos=Counter(p.get('site') for p in s['photos'])
    inventory=[]
    for key,t in sites.items():
        active=[i for i,v in t.get('interests',{}).items() if i in clients and v not in ('Rejected','Closed')]
        links.update(active)
        inventory.append(dict(id=key,location=t['name'],status=t['status'],area=t.get('area'),photos=photos[key],active=len(active),lat=t.get('lat'),lon=t.get('lon')))
    if location or status:
        linked={i for t in sites.values() for i in t.get('interests',{})}
        clients={i:c for i,c in clients.items() if i in linked}
    meetings=[];future=set()
    for e in s['meetings']:
        if e.get('client') not in clients or e.get('site') not in sites:continue
        when=parse_iso(e['time'])
        if not when:continue
        if not e.get('completed') and when>now:future.add(e['client'])
        if not within(when.date()) or outcome and e.get('outcome')!=outcome:continue
        state='Completed' if e.get('completed') else 'Upcoming' if when>now else 'Awaiting outcome'
        meetings.append(dict(id=e['id'],client=e['client'],site=e['site'],time=e['time'],state=state,outcome=e.get('outcome') or ''))
    people=[dict(id=i,stage=c.get('stage'),active=links[i],upcoming=i in future) for i,c in clients.items()]
    sold=set();cancelled=0
    for kind,key,old,new,at in history:
        if kind=='sites' and key in sites and new.get('status')=='Sold' and (old.get('status')!='Sold' or old.get('client')!=new.get('client')):
            if new.get('soldAt'):sold.add((key,new['soldAt']))
        if kind=='meetings' and not new and old.get('site') in sites and old.get('client') in clients and within(parse_iso(at).date()) and (not outcome or old.get('outcome')==outcome):cancelled+=1
    sold.update((k,t['soldAt']) for k,t in sites.items() if t['status']=='Sold' and t.get('soldAt'))
    sales=[dict(id=k,date=parse_iso(v).date().isoformat(),location=sites[k]['name']) for k,v in sorted(sold) if parse_iso(v) and within(parse_iso(v).date())]
    def rate(n,total):return round(100*n/total,1) if total else None
    done=sum(m['state']=='Completed' for m in meetings)
    unknown=sum(t['status']=='Sold' and not t.get('soldAt') for t in sites.values())
    charts={'Inventory':Counter(t['status'] for t in inventory),'Location':Counter(t['location'] for t in inventory),'Client stage':Counter(c['stage'] or 'Unknown' for c in people),'Appointments':Counter(m['state'] for m in meetings),'Meeting month':Counter(m['time'][:7] for m in meetings),'Sales month':Counter(r['date'][:7] for r in sales),'Sales quarter':Counter(r['date'][:4]+' Q'+str((int(r['date'][5:7])-1)//3+1) for r in sales),'Sales year':Counter(r['date'][:4] for r in sales)}
    return dict(inventory=inventory,clients=people,meetings=meetings,sales=sales,charts=charts,
        metrics={'Client conversion %':rate(sum(c['stage']=='Confirmed' for c in people),len(people)),'Meeting completion %':rate(done,len(meetings)),'Deleted appointments':cancelled,'Without photographs':sum(not t['photos'] for t in inventory),'Multiple active clients':sum(t['active']>1 for t in inventory),'No upcoming meeting':sum(not c['upcoming'] for c in people)},
        summary=f"{len(inventory)} current properties and {len(people)} clients. {done} of {len(meetings)} selected appointments completed. {len(sales)} dated sales. {unknown} currently sold properties lack sale dates.",
        coverage="Dates apply to meeting starts, deletions and recorded sale times in IST. Inventory and unique client stages are current. Rates use all selected clients or non-deleted appointments. No verified revenue or preference history available.")

