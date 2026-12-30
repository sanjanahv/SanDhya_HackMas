"""Generated, offline behavioral checks; results measure record handling, not visual accuracy."""
from pathlib import Path
import collections,datetime as dt,random,json,os
import language,questions,assistant_engine
import numpy as np
from ledger import IST
today=dt.datetime.now(IST).date()
counts=dict(clients=2000,properties=2000,sales=1500,meetings=1500,calendar=1500,photos=2000,noisy=1000,context=1000,unknown=1000)
def cases():
 for group,n in counts.items():
  for i in range(n):
   j=i%100
   name=['Neha','Priya','Mohan','Anika','Kiran','Ravi','Rahul','Aditya','Keerthi','Suraj'][j%10]+' '+['Mehra','Rao','Nair','Das','Sharma','Kapoor','Reddy','Naidu','Menon','Shetty'][j//10]
   site='BDA-%03d'%(i%1000)
   phrase=dict(
    clients=['status of the client named {}','what is the status of {}','read my notes on {}','show client details for {}','what are the notes for {}','contact information for {}','what is the status of buyer {}','show the status for {}','phone number for {}','what is the status of {} s plot'],
    properties=['show me {}','size of {}','where is {}','what is the status of {}','details of {}','give me the location of {}','show site {}','tell me about {}'],
    sales=['who was the last client we sold a site to','earliest recorded sale','when was the latest purchase','last buyer','first buyer','who bought our newest plot most recently','who was our earliest buyer','most recent sale','what site did we sell last','who did we sell to first'],
    meetings=['when is my next meeting with {}','when did we last meet {}','upcoming appointments with {}','completed meetings with {}','when is my next appointment with {}','last meeting with {}'],
    calendar=['calendar tomorrow','show my agenda for yesterday','my meetings tomorrow','appointments yesterday','what is on my calendar tomorrow','visits yesterday','upcoming visits tomorrow','calendar updates'],
    photos=['show me photos with {}','which plot has {}','pictures of a site near {}','show land beside {}','which photo contains {}'],
    noisy=['statUs OF {} ??','what IS the STATUS of {}!!','status of {}','the status of {}','what is the status for {}'],
    context=['show me that property','when did we meet her','what is his status','the previous client','show me that photo'],
    unknown=['status of the client named Unknown{}','buyer called Missing{}','how many projects did we complete last week','total revenue last month','what is the commission','what was the weather yesterday','details of the client named Unlisted{}','what is my profit','what is the market price','status of buyer named Absent{}'])
   arg=name
   k=i%len(phrase[group])
   if group=='properties':arg=site;k=(i//100+i)%8
   if group=='clients':k=(i//100)%10
   if group=='unknown':arg=str(i)
   if group=='noisy':
    # one internal deletion, e.g. voice spelling variants
    z=1+(i//100)%(len(name.split()[0])-1)
    arg=name[:z]+name[z+1:]
   if group=='photos':
    obj=['a coconut tree','a black gate','a bus','an excavator','a tall building','a blue wall','a wooden fence','a lamp post','a child holding a balloon','a parked scooter'][i//5%10]
    arg=obj+' beside '+['a road','a hedge','an apartment','a shed','a water tank','a pine tree','a driveway','a wire fence','a shop','a school'][i//50%10]
   query=phrase[group][k].format(arg)
   yield group,i,name,site,query

def state(i,name,site):
 person=str(i+5000);other='other'
 def time(days):return (today+dt.timedelta(days=days)).isoformat()+'T12:00'
 def plot(t,c,d):
  return dict(id=t,name='Sector '+str(i),status='Sold',number=str(i),client=c,interests={c:'Confirmed'},area=100,record='100',soldAt=time(d))
 def appt(d):
  return dict(id=str(d),time=time(d),completed=time(d) if d<0 else None,title='Site visit',client=person,site=site)
 plots=[plot(site,person,-1-i%10),plot('BDA-1001',other,-20-i%10)]
 if i%2:plots.reverse()
 return dict(clients=[dict(id=person,name=name,stage='Confirmed',notes='Corner '+str(i),phone=str(i),email=''),dict(id=other,name='Una Powers',stage='Confirmed')],sites=plots,meetings=[appt(1),appt(-1)],calendarChanges=[dict(id='chg',action='Updated',at=time(-2),time=time(1),client=person,title='Review')],photos=[dict(id='p'+person,site=site,client=person,address='Bengaluru'),dict(id='other',site='BDA-1001',client=other,address='Bengaluru')],projects=[])
def run():
 Path('tmp/seven').mkdir(parents=True,exist_ok=True)
 workload=list(cases())
 keys=sorted({questions.clean(q) for *_,q in workload})
 print('Unique prompts',len(keys),flush=True)
 cache={}
 for i in range(0,len(keys),24):
  batch=keys[i:i+24]
  scores=language.encode(batch)@language.weights
  for q,row in zip(batch,scores):cache[q]=(str(language.names[row.argmax()]),float(row.max()))
 predict=questions.predict
 questions.predict=lambda q:cache[q] if q in cache else predict(q)
 fail=collections.Counter();examples=collections.defaultdict(list)
 try:
  for group,i,name,site,q in workload:
   s=state(i,name,site);person=s['clients'][0]['id'];pid='p'+person
   ctx=dict(id=person,site=site,sale=True,photo=pid) if group=='context' else {}
   def rank(desc,allowed,**kwargs):
    return [dict(id=pid,score=.32)] if pid in allowed else []
   a=assistant_engine.run(q,s,rank,ctx,{},None)
   cs=a.get('clients',[]);ts=a.get('sites',[]);ev=a.get('events',[])
   passed=False
   if group in ('clients','noisy'):passed=cs==[person] and name in a['text']
   if group=='properties':passed=ts==[site] and site in a['text']
   if group=='sales':passed=cs==(['other'] if 'first' in q or 'earliest' in q else [person])
   if group=='meetings':passed=bool(ev) and ev[0]['id']==('-1' if 'last' in q or 'completed' in q else '1') and cs==[person]
   if group=='calendar':passed=a['kind']=='changes' if 'updates' in q else bool(ev) and len(ev)==1 and ev[0]['id']==('-1' if 'yesterday' in q else '1')
   if group=='photos':passed=a['kind']=='visual' and a['photos'][0]['id']==pid
   if group=='context':passed=[ts==[site],bool(ev) and ev[0]['id']=='-1',cs==[person],cs==['other'],a.get('photos',[{}])[0].get('id')==pid][i%5]
   if group=='unknown':passed=not cs and not ts and not ev and (a['kind']=='unavailable' or a.get('missingClient'))
   if not passed:
    fail[group]+=1
    if len(examples[group])<6:examples[group].append([q,a['text'][:100]])
 finally:questions.predict=predict
 report=dict(cases=len(workload),uniquePrompts=len(keys),passed=len(workload)-sum(fail.values()),counts=counts,failed=fail,examples=examples,scope='Generated record scenarios with local MiniLM. Photo ranking stubbed. Noise simulated. No cloud or microphone.')
 Path('tmp/seven/evaluation.json').write_text(json.dumps(report,indent=2))
 print(report,flush=True)
 if fail:raise SystemExit(1)
if __name__=='__main__':run()
