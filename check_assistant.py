import json,datetime as dt,os,shutil,tempfile
from pathlib import Path
from test_support import baseline
root=Path(tempfile.mkdtemp(dir='tmp'))
shutil.copyfile(baseline(),root/'flow.db')
os.environ['FLOW_DATA']=str(root)
import server
def ask(q,**args):
 return server.ask(dict(q=q,**args))
s=server.get()
fails=[]
for q in ["what is the status of the client named Dhyan","client called Dhyan","status of client Dhyan","status of Dhyan","status of the client named Dhyan Iyer"]:
 a=ask(q,context={'id':'1'})
 assert a['text'].startswith('No clients found for Dhyan') and a['clients']==[] and not a.get('sites') and not a.get('events'),a
assert len(ask("list all clients")['clients'])==len(s['clients'])
assert "Karthik Iyer" in ask("status of Kartik Iyer")['text']
assert ask("client named Kumar")['kind']=='clarify'
print("PASS missing names, retained context, directory, spelling and ambiguous surname",flush=True)
assert all(t['interests'] for t in s['sites'])
for c in s['clients']:
 for q in ["what is the status of the client named {}", "what is the status of {}'s plot","when is my next meeting with {}","What are the notes for {}?"]:
  a=ask(q.format(c['name']))
  if c['id'] not in a.get('clients',[]) or a['kind']=='visual':fails.append((q,c['name'],a['text']))
print('clients tested',len(s['clients']),'failures',fails,flush=True)
for q in ["What is the status of Kartik Iyer's plot","When is my next meeting with Karthik Iyer","What is the status of Rajesh Mehta","What is the status of Dev Patel","when is my next meeting with Sneha","what are my calendar updates","Who wants to continue","site 36","what is his status","How many meetings are pending?","what was my last meeting with Meera Nair","photo 17","how many properties do I have","what is my next meeting","list clients who rejected","schedule a meeting with Priya Reddy tomorrow at 4 pm"]:
 a=ask(q);print(q,a['kind'],a['text'],flush=True)
c={'id':'new_person','name':'Nandini Murthy','notes':'Wants two approaches','site':'BDA-090','phone':'00000','email':''}
server.change(dict(kind='clients',row=c))
assert 'Nandini Murthy' in ask('what is the status of Nandini Murthy')['text']
google=dict(events=[dict(time=(dt.datetime.now()+dt.timedelta(minutes=20)).isoformat(timespec='minutes'),title='Google test visit',id='e1',external=True,client=c['id'],site='',googleId='g',origin='Google Calendar')],**{'from':'2026-01-01','until':'2028-01-01'})
assert 'Google test visit' in ask('when is my next meeting with Nandini Murthy',google=google)['text']
assert 'Google test visit' not in ask('when is my next meeting with Nandini Murthy')['text']
assert not fails
print('PASS new client and mocked Google Calendar live event')

for q in ['how many projects did we complete last week','how many projects were completed yesterday','total projects finished this month']:
 a=ask(q)
 assert a['kind']=='unavailable' and not a.get('events') and 'project completions' in a['text'],a
for name in ['Dhyan','Dhyana Iyer','Riya Kumar','Karthik Iyers','Lina Dhawan']:
 a=ask('what is the status of the client named '+name)
 assert a.get('missingClient') and not a['clients'],a
s=server.get()
today=dt.date.today()
last=today-dt.timedelta(days=today.weekday()+1)
s['meetings']=[dict(id=str(i),title='Visit',site='',client='0',time=str(t)+'T12:00',completed=str(c)+'T14:00' if c else None) for i,(t,c) in enumerate([(last,None),(last,today),(last-dt.timedelta(days=10),last)])]
for q in ['how many meetings did we complete last week','how many meetings were completed last week']:
 a=server.answer(q,s,server.rank_photos,{})
 assert a['text'].startswith('1 completed meeting ') and [e['id'] for e in a['events']]==['2'],a
print('PASS project and meeting separation, explicit missing names and completion dates')
