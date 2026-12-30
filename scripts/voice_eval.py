"""Offline paired transcript and ASR evaluation. No microphone access or cloud requests."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import statistics
import sys
import tempfile
import time
import uuid
import wave

import numpy as np
import psutil
from nlp_eval import ROOT, NOW, fixture

sys.path.insert(0, str(ROOT))
QUESTIONS = json.loads((ROOT/'tests/voice_prompts.json').read_text(encoding='utf8'))
EXTRA = ['Which plots remain available?', 'Check the status of Mira Vale.',
         'Show B D A zero eight six.', 'How many meetings are scheduled tomorrow?',
         'Client named Zivari Omril', 'Show the sites still reserved.',
         'Find B D A zero eight five.', 'Show me all sold sites.']
# Compare to the same inference pipeline on clean text, separately from answer grading.
def distance(a, b):
    row = list(range(len(b)+1))
    for i, x in enumerate(a, 1):
        old, row = row, [i]
        for j, y in enumerate(b, 1):
            row.append(min(row[-1]+1, old[j]+1, old[j-1]+(x != y)))
    return row[-1]


def norm(s):
    return re.sub(r'[^\w\s\u0900-\u097f\u0c80-\u0cff]', '', s.casefold()).strip()


def stats(values):
    return {k:round(float(np.percentile(values,p)),1) for k,p in [('p50',50),('p95',95)]}


def read(stream):
    with wave.open(stream,'rb') as w:
        assert w.getnchannels()==1 and w.getsampwidth()==2
        a = np.frombuffer(w.readframes(w.getframerate()*21),dtype='<i2')
        assert .1 <= len(a)/w.getframerate() <= 20
        return np.interp(np.arange(0,len(a),w.getframerate()/16000),np.arange(len(a)),a).astype('<i2')


def manifest(path):
    seen = {}
    for row in json.loads(path.read_text(encoding='utf8')):
        assert row['consented'] is True and row['speaker'] and row['split'] in ('dev','heldout')
        source = (path.parent/row['file']).resolve()
        assert source.drive == ROOT.drive and source.is_relative_to(path.parent.resolve())
        for k in [('speaker',row['speaker']),('audio',hashlib.sha256(source.read_bytes()).hexdigest()),
                  ('text',norm(row['query']))]:
            assert seen.setdefault(k, row['split']) == row['split'], 'Split leakage'
        yield row, source


def contract(i, a):
    # Independent record checks on a defined subset. Scope is identity, count or
    # event and safe refusal, never literal response matching.
    sites=set(a.get('sites',[]))
    clients=set(a.get('clients',[]))
    events={r['id'] for r in a.get('events',[])}
    if i in (1,28,31,61):return sites=={'BDA-084','BDA-086'}
    if i==2:return clients=={'0','1','2','3'}
    if i==3:return clients=={'0'} and sites=={'BDA-083'} and a.get('kind')=='history'
    if i in (4,23,29):return clients=={'0'} and a.get('identity') is True
    if i in (5,21,22,24,25,27,47,64):return events=={'e2'}
    if i==6:return clients=={'0'}
    if i==7:return a.get('kind')=='visual' and not a.get('photos')
    if i==8:return {p['id'] for p in a.get('photos',[])}=={hashlib.sha256(b'1').hexdigest()}
    if i==9:return a.get('kind')=='history' and not clients
    if i in (10,19):return a.get('kind')=='clarify'
    if i in (11,26):return sites=={'BDA-083'}
    if i in (12,13,14,15,17,18):return a.get('kind')=='unavailable' and not sites
    if i==16:return a.get('kind')=='clarify' and not clients
    if i==20:return a.get('kind')=='calendar' and not events
    if i==30:return a.get('salesCount')==0
    if i==62:return clients=={'2'} and a.get('identity') is True
    if i==63:return sites=={'BDA-086'}
    if i==65:return bool(a.get('missingClient')) and not clients
    if i==66:return sites=={'BDA-085'}
    if i==67:return sites=={'BDA-085'}
    if i==68:return sites=={'BDA-083'}


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--manifest', type=Path)
    cli.add_argument('--india',action='store_true')
    cli.add_argument('--rescore',action='store_true',help='Reuse previous synthetic ASR output for dialogue scoring')
    cli.add_argument('--text',action='store_true')
    cli.add_argument('--noise',action='store_true')
    args = cli.parse_args()
    folder = ROOT/'tmp'
    folder.mkdir(exist_ok=True)
    os.environ.update(FLOW_DATA=tempfile.mkdtemp(dir=folder),FLOW_MODE='demo',FLOW_TEST_MEMORY='1',
                      PYTHON_DOTENV_DISABLED='1',OPENAI_API_KEY='',FLOW_CLOUD_DAILY_CALLS='0')
    import server, app_clock, speech, voice_service
    assert server.database == ':memory:'
    app_clock.override.set(NOW.replace(tzinfo=app_clock.IST))
    fixture(server)
    before = server.db.total_changes
    start = time.perf_counter
    proc = psutil.Process()
    stamp, cpu = start(), time.process_time()
    controls = set(range(40,47)) | {48,49,50}
    def ask(i, q, ctx):
        if not q or (i in controls and not args.manifest):
            return {}
        a = server.ask(dict(q=q,context=dict(ctx, voice=True)))
        for key,col in [('id','clients'),('site','sites')]:
            ctx.pop(key,None)
            if len(a.get(col,[]))==1:
                ctx[key]=a[col][0]
        if a.get('photos'):
            ctx['visualIds']=[r['id'] for r in a['photos']]
        return a
    def result(a):
        return {k:a.get(k) for k in ('kind','text','clients','sites','events','photos','missingClient')}
    jobs = [(dict(query=q,language='roman' if i in [21,22,27,28,29,30] else
                  'kn' if i in [23,24] else 'hi' if i in [25,26] else 'en'),None)
            for i,q in enumerate(QUESTIONS+EXTRA,1)]
    if args.manifest:
        jobs=list(manifest(args.manifest))
    assert not (args.manifest and (args.india or args.rescore or args.text or args.noise))
    mode='text' if args.text else 'human' if args.manifest else 'india' if args.india else 'synthetic'
    dest=folder/('p3-'+mode+('-noise' if args.noise else '')+'.json')
    cached={(r['lang'],r['i']):r for r in json.loads(dest.read_text(encoding='utf8'))['rows']} if args.rescore else {}
    if args.india:
        jobs=[(dict(job,language='en-IN-'+str(voice),index=i,wav=p),None)
              for voice in range(2) for i,(job,_) in enumerate(jobs,1)
              if (p:=folder/'india-voice'/f'{voice}-{i}.wav').exists()]
        assert jobs, 'Run scripts/voice_india.ps1 first'
    rows=[]
    rng=np.random.default_rng(462)
    for i,(job,source) in enumerate(jobs,1):
        i=job.get("index",i)
        if i not in (*range(32,41),52,53,54) or source:
            clean,spoken=({'thread':uuid.uuid4().hex} for _ in range(2))
        q=job['query']
        t=start()
        expected=ask(i,q,clean)
        rec=dict(i=i,lang=job['language'],ms=round((start()-t)*1000,2),kind=expected.get('kind'))
        if not source:
            rec['textCorrect']=contract(i,expected)
            rec.update(answer=expected.get('text'),sites=expected.get('sites'),clients=expected.get('clients'))
        if args.text:
            rows.append(rec)
            continue
        if not source and rec['lang'] in ('hi','kn'):
            continue  # English Piper is not a valid native-script source
        if args.rescore:
            rec={**cached[rec['lang'],i],**rec}
            hyp=rec['decoded']
        elif args.india:
            x=read(str(job['wav']))
        elif source:
            x=read(str(source))
            rec.update(split=job['split'],tags=job.get('tags',[]))
        else:
            t=start()
            x=read(io.BytesIO(speech.speak(dict(text=q)).body))
            rec['tts']=round((start()-t)*1000,1)
        if not args.rescore:
            if args.noise:
                noise=rng.normal(0, np.std(x)/np.sqrt(10), len(x))
                x=np.clip(x+noise,-32768,32767).astype('<i2')
            t=start()
            decoded=voice_service.decode(voice_service.audio_samples(x.tobytes()), job.get('locale','en' if not source else 'auto'))
            hyp=decoded['text']
            rec.update(asr=round((start()-t)*1000,1),uncertain=decoded['uncertain'],seconds=len(x)/16000)
            if not source:
                rec['decoded']=hyp
        a,b=norm(q),norm(hyp)
        rec.update(w=distance(a.split(),b.split()),nw=len(a.split()),c=distance(a,b),nc=len(a))
        t=start()
        actual=ask(i,hyp,spoken)
        rec['nlp']=round((start()-t)*1000,2)
        if not source:
            rec['textCorrect']=contract(i,expected)
            if contract(i,actual) is not None:rec['correct']=contract(i,actual)
            rec.pop('kindMatch',None)
            rec.pop('agreement',None)
        if expected:
            rec.update(kindMatch=actual.get('kind')==expected.get('kind'),agreement=result(expected)==result(actual))
        if job.get('expected'):
            rec['correct']=all(actual.get(k)==v for k,v in job['expected'].items())
        for tag,pattern in [('name',r'\b(?:karthik iyer|kartik ayer|mira vale|zivari omril|karthik)\b'),
                            ('date',r'\b(?:tomorrow|yesterday|quarter past three|last week|4 pm)\b')]:
            m=re.search(pattern,a)
            if m:rec[tag]=m[0] in b
        if 'b d a' in a:
            rec['id']=bool(expected.get('sites')) and actual.get('sites')==expected['sites']
        rows.append(rec)
    assert server.db.total_changes==before
    report=dict(count=len(rows),mode=mode,cpu=round(time.process_time()-cpu,2),wall=round(start()-stamp,2),
                peakMB=round(getattr(proc.memory_info(),'peak_wset',proc.memory_info().rss)/1e6,1),
                speakers=len({j['speaker'] for j,_ in jobs if 'speaker' in j}),writes=0)
    text_checks=[r['textCorrect'] for r in rows if r.get('textCorrect') is not None]
    if text_checks:report['cleanText']=[sum(text_checks),len(text_checks)]
    for key in ('ms','asr','tts','nlp'):
        times=[r[key] for r in rows if key in r]
        if times: report[key]=stats(times)
    for lang in sorted({(r['lang'],r.get('split','')) for r in rows if 'asr' in r}):
        group=[r for r in rows if (r['lang'],r.get('split',''))==lang]
        g=dict(n=len(group))
        for key in ('w','c'):
            g[key+'er']=round(sum(r[key] for r in group)/sum(r['n'+key] for r in group),4)
        for key in ('kindMatch','agreement','name','id','date','correct','uncertain'):
            vals=[r[key] for r in group if key in r]
            if vals:g[key]=[sum(vals),len(vals)]
        report[' '.join(lang).strip()]=g
    if args.rescore:
        report.update(rescored=True,original=json.loads(dest.read_text(encoding="utf8"))['report'])
        dest=dest.with_suffix('.rescored.json')
    dest.write_text(json.dumps(dict(report=report,rows=rows),ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(report))

if __name__=='__main__':
    main()
