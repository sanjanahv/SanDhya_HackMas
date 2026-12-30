"""Measure actual runtime; never substitutes targets for results."""
import os,sys,json,time,statistics,platform,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT);sys.path.insert(0,str(ROOT))
os.environ['OPENAI_API_KEY']=''
import requests
requests.sessions.Session.request=lambda *a,**k:(_ for _ in ()).throw(RuntimeError('External requests disabled'))

from concurrent.futures import ThreadPoolExecutor

def measure(fn,n):
    fn()
    values=[]
    for _ in range(n):
        t=time.perf_counter();fn();values.append((time.perf_counter()-t)*1000)
    return {'samples':n,'medianMs':statistics.median(values),'p95Ms':sorted(values)[min(n-1,int(n*.95))]}

def measure_concurrent(fn,n,workers):
    fn()
    t0=time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        values=list(pool.map(lambda _:(lambda s:(fn(),(time.perf_counter()-s)*1000)[1])(time.perf_counter()),range(n)))
    total_s=time.perf_counter()-t0
    return {'samples':n,'workers':workers,'throughputRps':round(n/total_s,2),'medianMs':statistics.median(values),'p95Ms':sorted(values)[min(n-1,int(n*.95))]}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);parser.add_argument('--concurrency',type=int,default=4);args=parser.parse_args()
    t=time.perf_counter();import server
    report={'hardware':platform.processor(),'python':platform.python_version(),'startupMs':(time.perf_counter()-t)*1000,'concurrency':args.concurrency,'recordLookup':measure(lambda:server.ask({'q':'list all clients'}),30),'concurrentRecordLookup':measure_concurrent(lambda:server.ask({'q':'list all clients'}),40,args.concurrency)}
    photos=server.get()['photos'];report['gallerySize']=len(photos)
    if photos:report['retrieval']=measure(lambda:server.rank_photos('tree beside a wall'),20)
    else:report['retrieval']={'status':'not run: no indexed photos'}
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
