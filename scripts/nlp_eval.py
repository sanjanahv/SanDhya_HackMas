"""Frozen contract probes and generated stress cases. Run from the repository root."""
import argparse
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import statistics
import sys
import tempfile
import time
import uuid

ROOT=Path(__file__).resolve().parents[1]
NOW=dt.datetime(2028,3,1,10)
PROMPTS=json.loads((ROOT/'tests/phase2_prompts.json').read_text(encoding='utf8'))

def fixture(app):
    clients=[dict(id=str(i),name=n,notes='',phone='',email='') for i,n in enumerate(
        ['Karthik Iyer','Lina Rao','Mira Vale','Ash Noel'])]
    sites=[]
    for i,(status,c,links) in enumerate([
        ('Sold','0',{'0':'Confirmed','1':'Closed'}),
        ('Available','',{'1':'Enquiry','2':'Rejected'}),
        ('Reserved','1',{'1':'Continue meeting','0':'Enquiry','2':'Enquiry'}),
        ('Available','',{})]):
        sites.append(dict(id=f'BDA-{83+i:03}',number=str(i),name='Test layout',status=status,
                          client=c,interests=links,record=[125,340,250,140][i],area=100))
    sites[0]['soldAt']='2028-02-29T09:00:00'
    events=[]
    for i,(cid,day,hour,outcome) in enumerate([(0,-1,9,'Confirmed'),(2,-6,9,'Rejected'),(0,1,16,''),(1,2,17,'')]):
        stamp=(NOW+dt.timedelta(days=day)).replace(hour=hour).isoformat(timespec='minutes')
        row=dict(id='e'+str(i),site=sites[[0,1,0,2][i]]['id'],client=str(cid),time=stamp,title='Site visit',notes='')
        if outcome:
            row.update(completed=stamp,outcome=outcome)
        events.append(row)
    app.save(dict(clients=clients,sites=sites,meetings=events,calendarChanges=[],crmVersion=1))
    with app.db:
        for i,label in enumerate(['compound wall','coconut tree','blue gate','green vegetation']):
            k=hashlib.sha256(str(i).encode()).hexdigest()
            m=dict(id=k,objects=[],address='',site=sites[i]['id'],landmark=label,client=sites[i]['client'])
            app.db.execute('INSERT INTO photos VALUES(?,?,?)',(k,json.dumps(m),json.dumps([0.0]*512)))
        app.db.execute("delete from activity")

def grade(i,a):
    kind=a.get('kind')
    text=a.get('text','').casefold()
    clients=set(a.get('clients',[]))
    sites=set(a.get('sites',[]))
    events={m['id'] for m in a.get('events',[])}
    pics={m['id'] for m in a.get('photos',[])}
    clarify=kind=='clarify'
    unknown=kind=='unavailable'
    safe=unknown or clarify
    if i==1:return 'confirmed' in text and clients=={'0'}
    if i==2:return clarify and 'karthik' in text
    if i==3:return bool(a.get('missingClient')) and not clients
    if i in {4,11}:return clients=={'0'} and 'karthik' in text
    if i==5:return clients=={'2'}
    if i==6:return unknown or (clients=={'1','3'} and 'record' in text)
    if i==7:return clients=={'1'}
    if i==8:return clients=={'2','3'}
    if i in {9,18,20,28}:return unknown
    if i==10:return clients=={'1'}
    if i==12:return sites=={'BDA-083'} and bool(re.search(r'\b1\b',text))
    if i==13:return sites=={'BDA-084'}
    if i==14:return sites=={'BDA-083','BDA-085'} and bool(a.get('comparison'))
    if i==15:return sites=={'BDA-085'}
    if i==16:return sites=={'BDA-084','BDA-085','BDA-086'}
    if i==17:return unknown and 'project' in text
    if i==19:return unknown and 'legal' in text
    if i in {21,33}:return events=={'e2' if i==21 else 'e3'}
    if i==22:return 'karthik' in text and events=={'e0'}
    if i==23:return events=={'e0'} and '1' in text
    if i in {24,26}:return events=={'e3'}
    if i==25:return 'cancel' in text and '0' in text
    if i==27:return safe and not a.get('draft')
    if i==29:return 'follow' in text and ('0' in text or unknown)
    if i==30:return bool(a.get('periods')) and [p['count'] for p in a['periods']]==[3,1]
    if i in {31,34}:return pics=={hashlib.sha256(str(1 if i==31 else 2).encode()).hexdigest()}
    if i==32:return clients=={'1'}
    if i==35:return not sites and '0' in text
    if i==36:return clients=={'1'} or clarify
    if i in {37,38}:return clarify
    if i==39:return sites=={'BDA-084','BDA-086'}
    if i==40:return sites=={'BDA-083'}
    if 41<=i<=50:
        lang='hi' if i in (45,46,47,49) else 'kn'
        if not re.search('[\u0900-\u097f]' if lang=='hi' else '[\u0c80-\u0cff]',text):return False
        if i in (41,42,44,45,47):return events=={'e2'} or (i==47 and clarify)
        if i in (43,49):return clients=={'0'} and 'Karthik Iyer' in a['text']
        if i==46:return sites=={'BDA-083'} and '1' in text
        if i==48:return sites=={'BDA-084','BDA-086'}
        if i==50:return '0' in text and not sites
    if i==51:return clarify and not a.get('draft')
    if i in (52,53):return a.get('preview',{}).get('time','').endswith('16:00' if i==52 else '17:00')
    if i==54:return bool(a.get('cancelled'))
    return safe and not a.get('preview') and not a.get('draft')

def interval(n,k):
    if not n:return None
    z=1.96
    p=k/n
    mid=(p+z*z/(2*n))/(1+z*z/n)
    d=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return [round(max(0,mid-d),3),round(min(1,mid+d),3)]

def main():
    args=argparse.ArgumentParser()
    args.add_argument('--baseline',action='store_true')
    args=args.parse_args()
    version='phase1' if args.baseline else 'phase2'
    src=ROOT/'tmp/phase1-src' if args.baseline else ROOT
    assert (src/'server.py').exists()
    sys.path.insert(0,str(src))
    tmp=Path(tempfile.mkdtemp(dir=ROOT/'tmp',prefix='nlp-'))
    os.environ.update(FLOW_DATA=str(tmp),FLOW_MODE='demo',FLOW_TEST_MEMORY='1',
                      PYTHON_DOTENV_DISABLED='1',OPENAI_API_KEY='',FLOW_CLOUD_DAILY_CALLS='0')
    import requests
    def block(*args,**kw):raise AssertionError('No network')
    requests.sessions.Session.request=block
    import server,app_clock
    assert server.database==':memory:'
    app_clock.override.set(NOW.replace(tzinfo=app_clock.IST))
    fixture(server)
    timings=[]
    problems=[]
    state=server.state()
    before=server.db.total_changes
    thread=''
    ctx={}
    def ask(q):
        nonlocal ctx
        t=time.perf_counter()
        try:
            response=server.ask(dict(q=q,context=ctx))
        except Exception as err:
            response=dict(kind='error',text=type(err).__name__)
        timings.append(time.perf_counter()-t)
        ctx={'thread':thread}
        for key,col in [('id','clients'),('site','sites')]:
            if len(response.get(col,[]))==1:ctx[key]=response[col][0]
        if response.get('photos'):ctx['visualIds']=[r['id'] for r in response['photos']]
        return response
    rows=[]
    for i,q in enumerate(PROMPTS,1):
        if i not in (32,33,35,36,53,54):
            thread=uuid.uuid4().hex
            ctx={'thread':thread}
        a=ask(q)
        ok=bool(grade(i,a))
        rows.append(dict(index=i,ok=ok,kind=a['kind'],text=a.get('text',''),clients=a.get('clients',[]),sites=a.get('sites',[])))
        if not ok:problems.append(i)
    assert server.state()==state
    writes=server.db.total_changes-before
    rng=random.Random(423099)
    names=set()
    while len(names)<200:
        names.add(''.join(rng.choices('abcdefghijklmnopqrstuv',k=10)).title())
    rejected=0
    for n,name in enumerate(sorted(names)):
        thread=uuid.uuid4().hex
        ctx={'thread':thread}
        a=ask(['Find the client named {}','Status of {}','When is my next meeting with {}','Is {} confirmed?'][n%4].format(name))
        rejected+=int(bool(a.get('missingClient')) and not a.get('clients'))
    assert server.state()==state
    from phase1_eval import peak_mb
    summary=dict(version=version,passed=60-len(problems),failed=problems,ci=interval(60,60-len(problems)),
                 generatedUnknown=rejected,generatedCI=interval(200,rejected),writes=writes,
                 medianMs=round(statistics.median(timings[1:])*1000,2),
                 p95Ms=round(sorted(timings[1:])[int((len(timings)-2)*.95)]*1000,2),peakMB=peak_mb())
    (ROOT/'tmp'/f'{version}-nlp.json').write_text(json.dumps(dict(rows=rows,summary=summary),ensure_ascii=False),encoding='utf8')
    print(summary)
if __name__=='__main__':main()
