"""Offline, resumable enrichment. Only modifies a separate database copy."""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import time
from PIL import Image, ImageOps

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from photo_features import VERSION, extract, languages, summarize
from vision import INDEX_VERSION

def run(folder: Path, force=False):
    path = (folder/'flow.db').resolve(strict=True)
    if (BASE/'storage/flow.db').exists() and path.samefile(BASE/'storage/flow.db'):
        raise ValueError("Work on a separate copy")
    db = sqlite3.connect(path)
    ids = db.execute('SELECT id FROM photos ORDER BY rowid').fetchall()
    changed = failures = 0
    start = time.perf_counter()
    for (key,) in ids:
        raw, = db.execute('SELECT meta FROM photos WHERE id=?',(key,)).fetchone()
        meta = json.loads(raw)
        feature = meta.get('features',{})
        previous = feature.get('ocr',{})
        if not force and (feature.get('version') == VERSION and meta.get('indexVersion') == INDEX_VERSION
                          and previous.get('languages') == languages() and previous.get('status')!='unavailable'):
            continue
        try:
            if len(key)!=64 or any(c not in '0123456789abcdef' for c in key):
                raise ValueError('Invalid id')
            source = path.parent/key
            if hashlib.sha256(source.read_bytes()).hexdigest()!=key:
                raise ValueError("Checksum mismatch")
            if (not force and feature.get('version')=='flow-regions-3.0' and
                previous.get('languages')==languages() and previous.get('status')=='read'
                and meta.get('indexVersion')==INDEX_VERSION):
                vec=json.loads(db.execute('SELECT vec FROM photos WHERE id=?',(key,)).fetchone()[0])
                fields=dict(features=summarize(feature['objects'],vec,previous_ocr=previous))
            else:
                with Image.open(source) as pic:
                    im = ImageOps.exif_transpose(pic).convert("RGB")
                im.thumbnail((2000,2000))
                vec, fields = extract(im)
            if previous.get('status')=='read' and fields['features']['ocr']['status']=='unavailable':
                raise RuntimeError("OCR unavailable")
            with db:
                updated = db.execute('UPDATE photos SET meta=?,vec=? WHERE id=? AND meta=?',
                                     (json.dumps({**meta,**fields}),json.dumps(vec),key,raw))
                if not updated.rowcount:
                    raise RuntimeError('Concurrent edit')
            changed += 1
        except (OSError, ValueError, RuntimeError) as exc:
            failures += 1
            print('Unchanged:',type(exc).__name__)
        if changed%10==0:
            print('Indexed',changed,'elapsed',round(time.perf_counter()-start,2),flush=True)
    print('Updated',changed,'failures',failures,'total',len(ids),'seconds',round(time.perf_counter()-start,2))
    db.close()
    return failures

def publish(folder):
    # Only derived observations, keyed by the original SHA. No CRM rows or image bytes.
    target=BASE/'visual-index'
    target.mkdir(exist_ok=True)
    with sqlite3.connect((folder/'flow.db').resolve().as_uri()+'?mode=ro',uri=True) as db:
        features={key:json.loads(meta)['features'] for key,meta in db.execute('select id,meta from photos')}
    if not features or any(f['version']!=VERSION for f in features.values()):
        raise ValueError('Incomplete migration')
    temp=target/'features.part'
    temp.write_text(json.dumps(features),encoding='utf8')
    temp.replace(target/'features.json')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('copy',type=Path)
    parser.add_argument('--force',action='store_true')
    parser.add_argument('--publish-features',action='store_true')
    args=parser.parse_args()
    if run(args.copy,args.force):
        sys.exit(1)
    if args.publish_features:
        publish(args.copy)
