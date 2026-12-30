"""Fixed final test split. A separate local JSON file can supply independently reviewed labels.
Run with --cases path for the same de-identified fixture. Keep unpublished data out of Git.
"""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import uuid
from nlp_eval import ROOT, PROMPTS, interval

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--baseline',action='store_true')
    p.add_argument('--cases',type=Path,default=ROOT/'tests/phase2_holdout.json')
    args=p.parse_args()
    data=json.loads(args.cases.read_text(encoding='utf8'))
    def norm(q):return re.sub(r'\W+',' ',q.casefold()).strip()
    seen={norm(q) for q in PROMPTS}
    for dialog in data:
        assert dialog
        for row in dialog:
            key=norm(row['query'])
            if not key or key in seen:raise ValueError('Duplicate input')
            seen.add(key)
            if set(row)-{'query','kind','clients','sites','events','contains','locale','missingClient','preview'}:
                raise ValueError('Unknown label')
    sys.path.insert(0,str(ROOT/'tmp/phase1-src' if args.baseline else ROOT))
    os.environ.update(FLOW_TEST_MEMORY='1',FLOW_MODE='demo',PYTHON_DOTENV_DISABLED='1',
        FLOW_DATA=tempfile.mkdtemp(dir=ROOT/'tmp',prefix='holdout-'),OPENAI_API_KEY='',FLOW_CLOUD_DAILY_CALLS='0')
    import requests
    def offline(*args,**kwargs):raise AssertionError('Transport disabled')
    requests.sessions.Session.request=offline
    import server,app_clock
    assert server.database==':memory:'
    app_clock.override.set(dt.datetime(2037,4,2,11,tzinfo=app_clock.IST))
    server.save(dict(crmVersion=1,calendarChanges=[],
        clients=[dict(id=k,name=n,phone='',email='',notes='') for k,n in [('aa','Yara Fenn'),('bb','Olin Jai'),('cc','Anjo Rai')]],
        sites=[dict(id=k,number=k[4:],record=size,area=size,name='Lake District',status=status,client=cid,
                    interests=links,soldAt='2037-03-13T15:20' if status=='Sold' else None)
            for k,size,status,cid,links in [('BDA-606',94,'Sold','cc',{'cc':'Confirmed'}),
                ('BDA-731',256,'Reserved','bb',{'bb':'Continue meeting','aa':'Enquiry'}),
                ('BDA-415',230,'Available','',{'aa':'Enquiry'})]],
        meetings=[dict(id='past',title='Review',site='BDA-606',client='cc',time='2037-03-13T14:20',
                       outcome='Confirmed',completed='2037-03-13T15:20'),
                  dict(id='pending',title='Site visit',site='BDA-731',client='bb',time='2037-04-03T10:10')]))
    start=server.db.total_changes
    outcomes=[]
    for dialog in data:
        thread=uuid.uuid4().hex
        ctx={'thread':thread}
        for row in dialog:
            try:
                a=server.ask(dict(q=row['query'],context=ctx))
                checks=[]
                if 'kind' in row:checks.append(a['kind'] in row['kind'])
                for k in ('clients','sites','events'):
                    ids=[e['id'] for e in a.get(k,[])] if k=='events' else a.get(k,[])
                    if k in row:checks.append(sorted(row[k])==sorted(ids))
                if 'contains' in row:checks.append(row['contains'].casefold() in a['text'].casefold())
                if 'missingClient' in row:checks.append(bool(a.get('missingClient'))==row['missingClient'])
                if 'preview' in row:checks.append(a.get('preview',{}).get('time')==row['preview'])
                if 'locale' in row:checks.append(bool(re.search({'kn':r'[\u0c80-\u0cff]','hi':r'[\u0900-\u097f]'}[row['locale']],a['text'])))
                ok=bool(checks) and all(checks)
                ctx={'thread':thread}
                for field,col in [('id','clients'),('site','sites')]:
                    if len(a.get(col,[]))==1:ctx[field]=a[col][0]
            except Exception:
                a={'kind':'error'}
                ok=False
            outcomes.append([len(outcomes)+1,ok,a['kind'],row.get('locale','en')])
    assert server.db.total_changes==start
    passed=sum(r[1] for r in outcomes)
    print('turns',len(outcomes),'sequences',len(data),'passed',passed,interval(len(outcomes),passed))
    print('misses',[(n,k) for n,ok,k,_ in outcomes if not ok])
    for lang in ('en','kn','hi'):
        group=[ok for _,ok,_,l in outcomes if l==lang]
        print(lang,sum(group),len(group))
if __name__=='__main__':main()
