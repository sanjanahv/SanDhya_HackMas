"""Offline labelled evaluation. See docs/PHASE1.md for the manifest contract."""
from __future__ import annotations
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import statistics
import sys
import tempfile
import time
from PIL import Image, ImageOps

BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))

def fingerprint(path):
    with Image.open(path) as src:
        im=ImageOps.exif_transpose(src).convert("L").resize((9,8))
        px=list(im.tobytes())
    return int(''.join(str(int(px[i]>px[i+1])) for i in range(72) if i%9<8),2)

def guard(splits):
    seen=[]
    for name,paths in splits.items():
        for p in paths:
            digest=hashlib.sha256(p.read_bytes()).digest()
            dh=fingerprint(p)
            for split,d,h in seen:
                if d==digest or (name!=split and (h^dh).bit_count()<=5):
                    raise ValueError(f"Duplicate or near duplicate in {split} and {name}. Review split.")
            seen.append((name,digest,dh))

def average(values):
    return round(statistics.mean(values),4) if values else None

def metrics(cases):
    positives=[(ids,expected) for ids,expected in cases if expected]
    negatives=[ids for ids,expected in cases if not expected]
    return dict(positive=len(positives),negative=len(negatives),
        recall1=average([len(set(ids[:1])&expected)/len(expected) for ids,expected in positives]),
        recall5=average([len(set(ids[:5])&expected)/len(expected) for ids,expected in positives]),
        precision5=average([len(set(ids[:5])&expected)/5 for ids,expected in positives]),
        MRR=average([next((1/i for i,k in enumerate(ids,1) if k in expected),0) for ids,expected in positives]),
        falsePositiveRate=average([bool(ids) for ids in negatives]),
        negativeRejection=average([not ids for ids in negatives]),
        matchDecisionAccuracy=average([bool(ids)==bool(expected) for ids,expected in cases]))

def peak_mb():
    if os.name=='nt':
        class Memory(ctypes.Structure):
            _fields_=[('cb',ctypes.c_ulong),('faults',ctypes.c_ulong),('peak',ctypes.c_size_t),
                      ('rest',ctypes.c_size_t*7)]
        counters=Memory()
        if ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),
                                                    ctypes.byref(counters),ctypes.sizeof(counters)):
            return round(counters.peak/1e6,1)
    else:
        import resource
        return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1)

def evaluate(manifest, folder, split):
    import requests
    def offline(*a,**kw):
        raise RuntimeError("Network disabled")
    requests.sessions.Session.request=offline
    os.environ.update(FLOW_DATA=str(folder),PYTHON_DOTENV_DISABLED='1',FLOW_CLOUD_DAILY_CALLS='0',
                      FLOW_MODE='demo',FLOW_TEST_MEMORY='0',OPENAI_API_KEY='')
    import server
    import visual_search as vs
    spec=json.loads(manifest.read_text(encoding='utf8'))
    root=BASE/'tmp/v3fixtures' if manifest.name=='phase1_cases.json' else manifest.parent
    paths={k:[root/p for p in v['images'].values()] for k,v in spec.items()}
    guard(paths)
    data=spec[split]
    start=time.perf_counter()
    ids={}
    for name,path in zip(data['images'],paths[split]):
        raw=path.read_bytes()
        info=server.inspect(raw)
        ids[name]=info['id']
        info.update(site='pending',client='',origin='No GPS',address='Unlinked')
        if not server.process(raw,info):
            raise ValueError('Duplicate fixture')
    index_time=time.perf_counter()-start
    reverse={v:k for k,v in ids.items()}
    output=dict(images=len(ids),indexSeconds=round(index_time,3),secondsPerImage=round(index_time/len(ids),3))
    from vision import embed,scene_query,background
    for version in ('v2','v3'):
        for fn in (embed,scene_query,background):
            fn.cache_clear()
        def query(text):
            return server.rank_photos(text,legacy=version=='v2',use_notes=False)
        results=[]
        warm=[]
        rows=[]
        for i,(text,truth) in enumerate(data['queries']):
            if not set(truth)<=ids.keys():
                raise ValueError('Unknown label')
            t=time.perf_counter()
            ranked=query(text)
            if not i:
                first=round(time.perf_counter()-t,4)
            t=time.perf_counter()
            query(text)
            warm.append(time.perf_counter()-t)
            predicted=[reverse[r['id']] for r in ranked if r.get('category')!=vs.NONE]
            results.append((predicted,set(truth)))
            rows.append(predicted)
        output[version]=dict(**metrics(results),firstSearch=first,warmMedian=round(statistics.median(warm),4),
                             warmMax=round(max(warm),4),ranked=rows)
    stored={reverse[m['id']]:m for m,_ in server.rows()}
    output['objectChecks']=average([(label in [d['label'] for d in stored[k]['features']['objects']])==truth
                                    for k,label,truth in data.get('objects',[])])
    output['ocrChecks']=average([any(label.casefold() in row['text'].casefold() for row in stored[k]['features']['ocr']['lines'])
                                 for k,label in data.get('ocr',[])])
    output['spatialChecks']=average([vs.assess(stored[k],vs.parse(q))['relationshipVerified']==truth
                                     for k,q,truth in data.get('spatial',[])])
    output['peakPythonMB']=peak_mb()
    output['assistant']=[]
    previous={}
    for text in data.get('assistant',[]):
        reply=server.ask(dict(q=text,context=previous))
        photos=[reverse[p['id']] for p in reply.get('photos',[])]
        output['assistant'].append([reply['kind'],photos])
        if photos:
            previous={'visualIds':[ids[k] for k in photos]}
    return output

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('manifest',type=Path)
    p.add_argument('--split',choices=['test','validation'],default='test')
    args=p.parse_args()
    folder=Path(tempfile.mkdtemp(dir=BASE/'tmp',prefix='v3-eval-'))
    result=evaluate(args.manifest,folder,args.split)
    (folder/'metrics.json').write_text(json.dumps(result,indent=2))
    print(folder,flush=True)
    print(json.dumps(result))
