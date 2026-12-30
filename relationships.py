"""Client interests are independent of parcel availability."""
from datetime import datetime,timedelta
from collections import Counter
import random
def decide(t,cid,result):
 links=t.setdefault('interests',{})
 if result=='Confirmed':
  for k,v in list(links.items()):
   if k!=cid and v!='Rejected':links[k]='Closed'
  t.update(client=cid,status='Sold')
 elif result=='Continue meeting':
  if t['status']=='Sold' and t['client']!=cid:
   links[t['client']]='Closed'
  t.update(client=cid,status='Reserved')
 elif result=='Rejected' and (not t['client'] or t['client']==cid):
  other=next((k for k,v in links.items() if k!=cid and v=='Continue meeting'),'')
  t.update(client=other,status='Reserved' if other else 'Available')
 links[cid]=result

def ensure_link(t,cid):
 if not cid:return
 links=t.setdefault('interests',{})
 if cid==t.get('client'):links[cid]='Confirmed' if t['status']=='Sold' else 'Continue meeting'
 else:links.setdefault(cid,'Enquiry' if t['status']!='Sold' else 'Closed')

def stage(s,cid):
 values=[t['interests'][cid] for t in s['sites'] if cid in t['interests']]
 for val in ['Confirmed','Continue meeting','Enquiry','Rejected','Closed']:
  if val in values:return val
 return 'New'

def migrate_links(s):
 if s.get('crmVersion'):return False
 names='Nisha Menon|Ananya Bhat|Abhinav Pillai|Sanjay Kulkarni|Isha Jain|Neha Shenoy|Aditya Prasad|Kavya Gowda|Harish Naidu|Deepa Krishnan|Rakesh Hegde|Swati Desai|Farhan Ali|Divya Murthy|Manoj Pai|Pooja Sinha|Ganesh Rao|Ritika Bose|Ajay Verma|Maya Dsouza|Siddharth Das|Rhea Joshi|Yusuf Khan|Lavanya Babu|Tejas Patil|Shruti Nair|Varun Singh|Aruna Devi|Sunil Kumar|Shalini Raj|Vivek Gupta|Aparna Suresh|Anand Narayan|Nikhil Kamath|Preeti Mishra|Girish Jain|Naveen Reddy|Leela Shetty|Rahul Mehta|Sonal Sharma|Arvind Prakash|Chitra Roy|Dhruv Kapoor|Sara Mathew'.split('|')
 notes=['Requested a copy of the layout plan.','Interested in wider road access.','Would like to visit with family.','Asked about nearby bus connections.','Prefers a quiet lane.','Needs a level site with space for a garden.','Asked for an evening walkthrough.','Wants to compare corner sites.','Prefers plots near a school.','Asked for boundary measurements.','Requested a second viewing.']
 rng=random.Random(48)
 people=[]
 for i,n in enumerate(names):
  c=dict(id='demo-'+str(i+1),name=n,phone='+91 00000 '+str(20400+i),email=n.lower().replace(' ','.')+'@example.com',notes=notes[i%len(notes)],demo=True)
  people.append(c)
  s['clients'].append(c)
 for i,t in enumerate(s['sites']):
  t['interests']={}
  if t.get('client'):
   ensure_link(t,t['client'])
  else:
   c=people[(i-8)%len(people)]
   status=['Continue meeting','Enquiry','Rejected','Continue meeting','Confirmed','Enquiry','Confirmed','Continue meeting','Rejected','Enquiry','Continue meeting'][i%11]
   decide(t,c['id'],status)
  if i%3==0 and t['status']!='Sold':
   c=rng.choice([c for c in people if c['id'] not in t['interests']])
   t['interests'][c['id']]='Enquiry' if i%2 else 'Rejected'
 now=datetime.now()
 for i,c in enumerate(people):
  t=next(t for t in s['sites'] if c['id'] in t['interests'])
  when=now-timedelta(days=2+i//3)
  status=t['interests'][c['id']]
  entry=dict(id='history-'+str(i),client=c['id'],site=t['id'],time=when.strftime('%Y-%m-%d')+'T'+['09:30','12:00','16:00'][i%3],title=['Site visit','Layout review','Discovery call'][i%3],notes=c['notes'],demo=True)
  if status in ('Confirmed','Rejected','Continue meeting'):entry.update(completed=entry['time'],outcome=status)
  s['meetings'].append(entry)
 for e in s['meetings']:
  t=next((t for t in s['sites'] if t['id']==e['site']),None)
  if t:ensure_link(t,e['client'])
 s.update(crmVersion=1,calendarChanges=[])
 return True

def demo_photos(db,s):
 import json
 for key,meta in db.execute("select id,meta from photos").fetchall():
  m=json.loads(meta)
  if not m.get('ref') or m.get('client') or m.get('manual'):continue
  if m.get('referenceClients'):continue
  num=int(m['file'].split('-')[1])
  t=s['sites'][(num-1)%len(s['sites'])]
  m['referenceClients']=list(t['interests'])
  m['demoReference']=True
  db.execute('update photos set meta=? where id=?',(json.dumps(m),key))
