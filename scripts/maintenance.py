"""Local-only preflight, inventory and verified backup/restore utilities."""
from pathlib import Path
import argparse,hashlib,json,shutil,sqlite3,sys,platform,importlib.util,os
from contextlib import closing
ROOT=Path(__file__).resolve().parents[1]
DATA=Path(os.getenv('FLOW_DATA',str(ROOT/'storage'))).resolve()

def hashes(folder):
    return {str(p.relative_to(folder)):hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.rglob('*') if p.is_file() and '.git' not in p.parts}

def inventory():
    result={'python':platform.python_version(),'root':str(ROOT),'photos':hashes(ROOT/'test-data'),'models':hashes(ROOT/'models'),'manifest':hashlib.sha256((ROOT/'manifest.json').read_bytes()).hexdigest()}
    data=DATA/'flow.db'
    if data.exists():
        with closing(sqlite3.connect(data.as_uri()+'?mode=ro',uri=True)) as db:
            state=json.loads(db.execute('SELECT content FROM state').fetchone()[0])
            result['records']={k:len(state.get(k,[])) for k in ('clients','sites','meetings')}
    return result

def backup(destination):
    destination=destination.resolve()
    if destination.exists():raise ValueError('Choose a new backup directory')
    for source in (DATA,ROOT/'test-data',ROOT/'models'):
        if destination==source.resolve() or source.resolve() in destination.parents:raise ValueError('Backup destination must be outside source data folders')
    destination.mkdir(parents=True)
    for name in ('storage','test-data','models'):
        source=DATA if name=='storage' else ROOT/name
        if source.exists():shutil.copytree(source,destination/name,ignore=shutil.ignore_patterns('*-wal','*-shm','*-journal'))
    for name in ('manifest.json','parcels.json'):
        shutil.copy2(ROOT/name,destination/name)
    # SQLite backup API includes committed WAL data in the copied database.
    source=DATA/'flow.db'
    if source.exists():
        with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as a,closing(sqlite3.connect(destination/'storage'/'flow.db')) as b:a.backup(b)
    report=hashes(destination)
    (destination/'checksums.json').write_text(json.dumps(report,indent=2))
    return {'backedUpFiles':len(report),'destination':str(destination)}

def restore(source,destination):
    source=source.resolve();destination=destination.resolve()
    expected=json.loads((source/'checksums.json').read_text())
    for name,digest in expected.items():
        path=(source/name).resolve()
        if source not in path.parents or not isinstance(digest,str) or len(digest)!=64:raise ValueError('Invalid backup manifest')
    if set(hashes(source))-{'checksums.json'}!=set(expected):raise ValueError('Backup file set differs from manifest')
    if any(not (source/p).exists() or hashlib.sha256((source/p).read_bytes()).hexdigest()!=h for p,h in expected.items()):raise ValueError('Backup verification failed')
    if destination.exists():raise ValueError('Restore requires a new empty destination')
    shutil.copytree(source,destination)
    if any(hashlib.sha256((destination/p).read_bytes()).hexdigest()!=h for p,h in expected.items()):raise ValueError('Restore verification failed')
    return {'restoredFiles':len(expected),'destination':str(destination)}

def preflight():
    packages={n:importlib.util.find_spec(n) is not None for n in ('fastapi','numpy','onnxruntime','tokenizers','PIL','shapely','piper_tts','jwt')}
    models={name:(ROOT/'models'/name).exists() for name in ('vision_model_quantized.onnx','text_model_quantized.onnx','detr.onnx','language/model_quantized.onnx','language/en_US-lessac-medium.onnx')}
    return {'root':str(ROOT),'onDDrive':ROOT.drive.upper()=='D:','python':platform.python_version(),'packages':packages,'models':models,'frontendBuilt':(ROOT/'dist/index.html').exists(),'cloud':'Not tested; live checks require an authorized budget','offline':{'typedRecords':True,'imageSearch':all(models.values()),'mapTiles':False,'microphoneRecognition':False}}

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('operation',choices=('inventory','preflight','backup','restore'))
    parser.add_argument('--destination',type=Path)
    parser.add_argument('--source',type=Path)
    args=parser.parse_args()
    if args.operation=='backup':result=backup(args.destination.resolve())
    elif args.operation=='restore':result=restore(args.source.resolve(),args.destination.resolve())
    elif args.operation=='inventory':result=inventory()
    else:result=preflight()
    print(json.dumps(result,indent=2))
