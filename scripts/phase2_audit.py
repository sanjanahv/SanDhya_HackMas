"""Local source and preservation audit. Print counts and file paths only."""
from pathlib import Path
import hashlib
import json
import re
import sqlite3
import subprocess
import sys
from contextlib import closing

ROOT=Path(__file__).resolve().parents[1]
REF='71938f997a185c9adedecd5481a428ba05d2af35'

def git(*args):
    return subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),*args],cwd=ROOT)

def export():
    target=ROOT/'tmp/phase1-src'
    if target.exists():raise FileExistsError('Use an empty tmp/phase1-src location to preserve prior work.')
    target.mkdir(parents=True)
    for f in git('ls-tree','-r','--name-only',REF).decode().splitlines():
        if '/' not in f and f.endswith('.py') or f=='models/runtime-manifest.json':
            dest=target/f
            dest.parent.mkdir(exist_ok=True)
            dest.write_bytes(git('show',REF+':'+f))
    print('Extracted Python and model manifest',REF)

def source():
    prompts=json.loads((ROOT/'tests/phase2_prompts.json').read_text(encoding='utf8'))
    seed=json.loads((ROOT/'demo_seed.json').read_text(encoding='utf8'))
    names=sum(seed.values(),[])
    candidates=list(ROOT.glob('*.py'))+list(ROOT.glob('*.ts'))+list(ROOT.glob('*.tsx'))
    findings=[]
    n=0
    for path in candidates:
        if path.stem.startswith(('test','verify','check_','evaluate_')) or path.name=='landmark_test.py':continue
        code=path.read_text(encoding='utf8').casefold()
        n+=1
        for category,terms in [('demo names',names),('acceptance wording',prompts)]:
            if any(text.casefold().rstrip('?.') in code for text in terms):
                findings.append([path.name,category])
        if re.search(r'\bbda-\d{2,}\b|\b20\d\d-\d\d-\d\d\b',code):
            findings.append([path.name,'literal site/date'])
    print('Scanned root production candidates',n,'flags',findings)
    print('Tracked environment files excluding sample',len([x for x in git('ls-files','.env*').decode().splitlines() if x!='.env.example']))

def storage():
    sys.path.insert(0,str(ROOT))
    from model_assets import verify_file
    weights=json.loads((ROOT/'models/runtime-manifest.json').read_text())['weights']
    print('Verified weights',len(weights),'bytes',sum(Path(verify_file(k)).stat().st_size for k in weights))
    directory=ROOT/'storage'
    inventory={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.iterdir() if p.is_file()}
    before=json.loads((ROOT/'tmp/p2baseline.json').read_text(encoding='utf8'))
    if before!=inventory:raise AssertionError('Storage differs from starting inventory')
    with closing(sqlite3.connect((directory/'flow.db').as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
        if db.execute('pragma integrity_check').fetchone()!=('ok',):raise AssertionError('Integrity check failed')
        snapshot=json.loads(db.execute('select content from state').fetchone()[0])
        photos=[x for x, in db.execute('select id from photos')]
        print('Unchanged files',len(inventory),'SQLite OK', {k:len(snapshot[k]) for k in ('sites','clients','meetings')},
              'photos',len(photos),'original SHA matches',sum(inventory.get(i)==i for i in photos))

if __name__=='__main__':
    if '--export' in sys.argv:export()
    else:
        source()
        if '--storage' in sys.argv:storage()
