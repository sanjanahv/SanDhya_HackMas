"""Data-driven query regression tests. Never write to the user's database."""
import tempfile,os,datetime as dt,random,copy,sqlite3
from pathlib import Path
tmp=Path(tempfile.mkdtemp(dir='tmp'))
os.environ['FLOW_DATA']=str(tmp)
with sqlite3.connect('file:storage/flow.db?mode=ro',uri=True) as src,sqlite3.connect(tmp/'flow.db') as dest:src.backup(dest)
import server
from questions import answer
from sales import history_answer
from questions import period
s=server.get()
passed=0
bad=[]
def check(q,ok,state=s,ctx={}):
 global passed
 a=answer(q,state,server.rank_photos,ctx)
 if not ok(a):
  bad.append((q,a['text'][:110]))
  print('FAIL',bad[-1],flush=True)
 else:passed+=1
def latest(a):
 return a.get('clients')==['demo-8'] and a.get('sites')==['BDA-002'] and 'Kavya Gowda' in a['text'] and '13 sold' in a['text']
for q in ['who was the last client We sold a site to','who bought our most recent plot','who was the latest buyer','which customer bought a site last','who did we sell to last','show the last sale','name our most recent buyer','last sold property','our latest deal','what was the last plot sold','last buyer','when was our latest sale','which site did we sell most recently','who purchased the newest site most recently','who was the last customer to buy a plot']:
 check(q,latest)
for q in ['first sale','who bought our first site','earliest recorded purchase','who was the oldest buyer by sale date']:
 check(q,lambda a:a.get('sites')==['BDA-037'])
for q in ['how many plots are sold','list sold sites','show all sold properties','number of sold parcels']:
 check(q,lambda a:len(a.get('sites',[]))==19)
for q in ['show the last three sales','last 3 sites sold','show the latest three deals']:
 check(q,lambda a:len(a.get('sites',[]))==3)
for q in ['total revenue from sales','how much did we sell for','what was the sale price','what was the commission on the last sale']:
 check(q,lambda a:not a.get('sites') and not a.get('events') and 'amounts' in a['text'])
for q in ['how many meetings are pending','count meetings awaiting outcomes']:
 check(q,lambda a:'awaiting' in a['text'].lower() and all(not e.get('completed') for e in a['events']))
for q in ['how many projects did we complete last week','what is the number of projects finished this year','total projects done last month']:
 check(q,lambda a:a['kind']=='unavailable' and not a.get('events'))
for q in ['list all clients','show me every client','how many clients do I have']:
 check(q,lambda a:len(a.get('clients',[]))==52)
for i in range(30):
 check('status of the client named Unknown'+str(i)+' Kumar',lambda a:a.get('missingClient') and not a.get('clients'),ctx={'id':'1'})
for c in s['clients']:
 for template in ['what is the status of the client named {}','when is my next meeting with {}','show notes for {}','what is the status of {}']:
  check(template.format(c['name']),lambda a:c['id'] in a.get('clients',[]) and a['kind']!='visual')
for q in ['who rejected the last site','who was the most recent client that rejected a site','who was the last client to confirm']:
 check(q,lambda a:a['kind']=='history' and bool(a.get('clients')))
for q in ['what is the status of the client named Dhyan','status of buyer named Rhea Nair','status of the client called Naveen Mehta']:
 check(q,lambda a:a.get('missingClient') and not a['clients'])
# A nearest neighbour cannot establish a child holding an object.
check('which plot had a child holding a balloon',lambda a:a['kind']=='visual' and
      not any(r.get('accepted') for r in a['photos']) and bool(a.get('morePhotos')))
for q in ['show me photos with a water tank','the picture near the coconut trees','find the plot with the blue gate']:
 check(q,lambda a:a['kind']=='visual' and len(a['photos'])>0)
for q in ['show upcoming meetings','which meetings did we complete last week','what is on my calendar tomorrow']:
 check(q,lambda a:a['kind']=='calendar')
check('list clients who rejected',lambda a:a['kind']=='records' and all(c['stage']=='Rejected' for c in s['clients'] if c['id'] in a['clients']))
check('who bought BDA-002',lambda a:a['clients']==['demo-8'])
check('how many plots did we sell last week',lambda a:'recorded sold site' in a['text'] or 'no recorded sale date' in a['text'])
check('when did we sell to Kavya Gowda',lambda a:a['clients']==['demo-8'])
check("what's the status of BDA-025",lambda a:a['sites']==['BDA-025'])
check('last sale',lambda a:not a['clients'] and 'date' in a['text'],dict(s,meetings=[]))
check('last sale',lambda a:not a['clients'],dict(s,sites=[]))
check('last sale',lambda a:'demo-8' in a['clients'] and len(a['clients'])==2,dict(s,meetings=s['meetings']+[dict(client='1',site='BDA-083',completed='2026-12-24T12:00',outcome='Confirmed')]))
check('latest sale',lambda a:a['clients']==['1'],dict(s,sites=[{**t,'soldAt':'2026-12-25T09:21'} if t['id']=='BDA-083' else t for t in s['sites']]))
print('Queries',passed,len(bad),flush=True)
# Vary chronology, list order, dates, ties, mismatched clients, current sale state.
rng=random.Random(734)
today=dt.date(2026,12,28)
for n in range(200):
 sites=[];meetings=[];people={};eligible=[]
 for i in range(1+n%12):
  k=str(i);people[k]={'name':'Person '+k}
  t=dict(id='BDA-'+k,client=k,status=rng.choice(['Sold','Sold','Available']),number=k,name='Town')
  sites.append(t)
  date=dt.datetime(2026,12,1)+dt.timedelta(days=rng.randrange(26))
  kind=rng.choice(['Confirmed','Confirmed','Rejected','Continue meeting'])
  assigned=rng.choice([k,k,'unrelated'])
  meetings.append(dict(site=t['id'],client=assigned,completed=date.isoformat(),outcome=kind))
  if kind=='Confirmed' and assigned==k and t['status']=='Sold':eligible.append((date,k))
 rng.shuffle(sites);rng.shuffle(meetings)
 for mode in ('latest','earliest'):
  a=history_answer(mode+' sale','sales',1,sites,people,meetings,'',period,today)
  extreme=(max if mode=='latest' else min)([d for d,k in eligible],default=None)
  assert set(a['clients'])=={k for d,k in eligible if d==extreme},(n,mode,a)
  passed+=1
print('Total',passed,'failed',len(bad))
assert not bad,bad

# Exercise actual writes against this isolated copy. A subsequent edit must not reorder a sale.
t=next(t for t in s['sites'] if t['status']=='Available')
def edit(status,client):
 current=next(x for x in server.get()['sites'] if x['id']==t['id'])
 state=server.change(dict(kind='sites',row=dict(current,status=status,client=client)))
 return next(x for x in state['sites'] if x['id']==t['id'])
sold=edit('Sold','0')
assert sold['soldAt'] and edit('Sold','0')['soldAt']==sold['soldAt']
assert server.ask({'q':'who was our most recent buyer'})['clients']==['0']
assert not edit('Available','').get('soldAt')
print('PASS timestamp creation, persistence, latest buyer and clearing')
