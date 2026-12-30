"""Optional operator-reviewed evidence. Never accept attestations from a browser."""
import datetime as dt
import json
import os
from functools import lru_cache
from pathlib import Path
from geo_core import valid, geometry


@lru_cache(2)
def read(path,version):
    rows={}
    for record in json.loads(path.read_bytes()):
        if not all(isinstance(record.get(k),str) and record[k].strip() for k in
                   ('kind','id','role','reference','method','verifiedAt','authority')):continue
        stamp=dt.datetime.fromisoformat(record['verifiedAt'])
        if not stamp.tzinfo or stamp>dt.datetime.now(dt.timezone.utc):continue
        key=(record['kind'],record['id'],record['revision'],record['role'],record.get('site'))
        # Conflicting references require a new review before displaying a badge.
        rows[key]=None if key in rows else record
    return rows


def registry():
    file=os.getenv('FLOW_REVIEWED_EVIDENCE')
    if not file:return {}
    path=Path(file)
    try:return read(path,path.stat().st_mtime_ns)
    except (TypeError,ValueError,KeyError,OSError,AttributeError):return {}


def apply(records,kind,key,g):
    """Only exact reviewed snapshots qualify. The operator is the trust boundary."""
    def get(role,site=None):
        return records.get((kind,key,g['revision'],role,site))

    def mark(obj,record):
        obj.update(verified=True,verifiedAt=record['verifiedAt'],method=record['method'],
                   authority=record['authority'],evidenceReference=record['reference'])

    for role in ('pin','capture','display'):
        pt=g.get(role)
        rec=get(role)
        if rec and valid(rec) and valid(pt)==valid(rec):mark(pt,rec)
    if kind=='site':
        rec=get('boundary')
        if rec and g.get('boundary'):
            try:
                if geometry(rec['boundary']).equals(geometry(g['boundary'])):mark(g,rec)
            except (TypeError,ValueError,KeyError,IndexError):pass
    else:
        for k,link in g['links'].items():
            rec=get('link',k)
            if rec and link['status']=='confirmed':mark(link,rec)
