"""Read-only answers about dated outcomes and currently sold plots."""
import datetime as dt
import re
from collections import defaultdict

def timestamp(value):
    if not isinstance(value,str): return None
    try:
        t=dt.datetime.fromisoformat(value)
        if t.tzinfo:
            t=t.astimezone(dt.timezone(dt.timedelta(hours=5,minutes=30))).replace(tzinfo=None)
        return t
    except ValueError:
        return None

def history_answer(q, intent, score, sites, people, meetings, cid, period, today):
    def has(pattern):
        return bool(re.search(r'\b(?:'+pattern+r')\b',q))
    def result(text, rows=()):
        return dict(kind='history',text=text,clients=list(dict.fromkeys(c for _,c,_ in rows if c in people)),sites=list(dict.fromkeys(t['id'] for _,_,t in rows)))
    if has('photos?|pictures?|images?|calendar|schedule|book|reschedule|cancel|notes?|phone|email|contact|remind|appointments?'):return
    recency=has('last|first|earliest|latest|newest|most recent|previous|recently|recent|oldest|when|yesterday|today|this week|this month|timeline|date|before|since')
    decision=has('rejected|reject|rejections?|declined|decline|turned down|turned us down|said no|confirmed|confirm|said yes|decisions?|continue meeting|another meeting|further meeting|continue the meeting')
    sale=has('sold|sell|purchased?|bought|buy|acquired|sales?|transactions?|deals?|purchasers?') or (has('buyers?|customers?') and recency and intent=='sales' and not decision)
    if has('meet|meetings?|calls?|visits?') and not decision:return
    if not sale and not (decision and (recency or has('decisions?|recorded outcomes') or (intent=='outcomes' and has('yesterday|recorded|most recently')))):return
    if has('unsold|not sold|not yet sold|not confirmed|not rejected|yet to sell'):return
    if has('price|revenue|money|how much|worth|value|profit|amount|commission|paid|cost'):
        return result("FlowFiles has no transaction amounts for that calculation.")
    if has('next|tomorrow|future|predict|forecast') and sale:
        return result("I can't predict future sales from recorded confirmations.")
    try:span=period(q,today)
    except ValueError:return result("Please check the date and try again.")
    if has('quarter|since|before|after|between|year|past \d+|last \d+ (days|weeks|months)') or (not span and has(r'20\d\d')):
        return result("Please specify one calendar day, week or month for this search.")
    temporal=bool(span) or recency
    if sale and not temporal and not has('who|whose|buyer|buyers|customer|clients?|purchaser|purchased|bought|buy|sales?|deals?|transactions?|to whom') and not cid:return
    if not cid and (has(r'(?:did|has) [a-z]+(?: [a-z]+)? (?:buy|purchase|bought)') or has(r'sold to [a-z]+(?: [a-z]+)?$')) and not has('who|whom|we|they|you|today|last week|yesterday|last month|this month|last|first|recently|us'):
        return result("I couldn't identify that buyer. Please check the registered name.")
    for loc in ('kengeri','anjanapura','banashankari','smv','visvesvaraya','arkavathy','nagarbhavi'):
        if has(loc):
            key='visvesvaraya' if loc=='smv' else loc
            sites=[t for t in sites if key in t['name'].lower()]
    lookup={t['id']:t for t in sites}
    outcomes=[]
    for m in meetings:
        time=timestamp(m.get('completed'))
        c=m.get('client')
        if not time or time.date()>today or m.get('external') or not c or (cid and c!=cid) or m.get('site') not in lookup:continue
        outcomes.append((time,c,lookup[m['site']],m.get('outcome')))
    unknown=0
    if sale:
        confirmed=defaultdict(list)
        for time,c,t,outcome in outcomes:
            if outcome=='Confirmed':confirmed[t['id'],c].append(time)
        rows=[]
        for t in sites:
            c=t.get('client')
            if t['status']!='Sold' or (cid and cid!=c):continue
            # A repeated follow-up must not move a sale to the top of the list.
            time=timestamp(t.get('soldAt')) or min(confirmed[t['id'],c],default=None)
            if not time or time.date()>today:
                unknown+=1
                if temporal:continue
            rows.append((time,c,t))
        noun="sale confirmation"
    else:
        wanted=('Rejected' if has('reject|rejected|rejections?|declined|decline|said no|turned down|turned us down') else
                'Continue meeting' if has('continue meeting|another meeting|further meeting|continue the meeting') else
                'Confirmed' if has('confirmed|confirm|said yes') else None)
        rows=[(time,c,t) for time,c,t,outcome in outcomes if outcome and (not wanted or outcome==wanted)]
        noun={'Rejected':'rejection','Confirmed':'confirmation','Continue meeting':'follow-up decision',None:'decision'}[wanted]
    if span:rows=[r for r in rows if span[0]<=r[0].date()<span[1]]
    caveat=''
    if temporal and unknown:
        caveat=f" {unknown} sold "+("site has" if unknown==1 else "sites have")+" no recorded sale date."
    if not rows:
        if unknown:return result("I can't establish the sale order or count for that period."+caveat)
        return result("No matching "+("sales" if sale else noun+"s")+" recorded"+(" in that period" if span else "")+".")
    first=has('first|oldest|earliest')
    rows.sort(key=lambda r:r[0] or dt.datetime.min,reverse=not first)
    count=has('how many|count|total|number of')
    buyers=has('how many (?:unique |distinct )?(?:buyers|clients|customers|people)|count (?:buyers|clients|customers)')
    limit=re.search(r'\b(?:last|latest|first|recent|previous|newest|oldest) (\d+|two|three|four|five|ten)\b',q)
    singular=has('first|last|latest|most recent|most recently|earliest|newest|previous|oldest|when') and not has('last week|last month|last weekend|previous week|previous month|last monday|last tuesday|last wednesday|last thursday|last friday|last saturday|last sunday')
    if not count and limit:
        n=int(limit[1]) if limit[1].isdigit() else dict(two=2,three=3,four=4,five=5,ten=10)[limit[1]]
        rows=rows[:n]
        if not rows:return result("Please request at least one result.")
    elif not count and singular:
        rows=[r for r in rows if r[0]==rows[0][0]]
    def name(c):return people.get(c,{}).get('name') or 'Unknown buyer'
    def describe(r):
        when,c,t=r
        return name(c)+' · '+t['id']+' (site '+str(t['number'])+')'+(when.strftime(' on %d %B %Y at %I:%M %p') if when else '')
    if count:
        num=len({c for _,c,_ in rows if c}) if buyers else len(rows)
        metric='buyer' if buyers and sale else 'client' if buyers else ('sold site' if sale else noun)
        text=f"{num} recorded {metric}"+('s' if num!=1 else '')+'.'
    elif len(rows)==1:
        prefix=('Earliest' if first else 'Latest')+' recorded '+noun if singular else ('Sold to' if sale else noun.capitalize())
        text=prefix+' — '+describe(rows[0])+'.'
    else:
        text=(("Tied for "+("earliest" if first else "latest")+" recorded "+noun) if singular and not limit else str(len(rows))+' matching records')+' — '+', '.join(describe(r) for r in rows[:3])+('.' if len(rows)<=3 else ' and more.')
    return result(text+caveat,rows)
