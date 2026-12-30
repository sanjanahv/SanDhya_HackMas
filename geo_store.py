"""Read projections and append-only, explicitly confirmed spatial revisions."""
import datetime as dt
import json
import geo_evidence
from functools import lru_cache
from copy import deepcopy
from pathlib import Path
from fastapi import HTTPException
from geo_core import distance, geometry, legacy, metrics, observe, point, valid, inside

DDL="""CREATE TABLE IF NOT EXISTS geo_history(
 kind TEXT NOT NULL, entity TEXT NOT NULL, revision INTEGER NOT NULL,
 action TEXT NOT NULL, before_json TEXT NOT NULL, after_json TEXT NOT NULL,
 actor TEXT NOT NULL, at TEXT NOT NULL, note TEXT NOT NULL,
 PRIMARY KEY(kind,entity,revision))"""


def revisions(db,kind):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='geo_history'").fetchone():
        return {}
    return {k:json.loads(v) for k,v,_ in db.execute(
        'SELECT entity,after_json,max(revision) FROM geo_history WHERE kind=? GROUP BY entity',(kind,))}


@lru_cache(8192)
def measured(text):
    return metrics(geometry(json.loads(text)))


@lru_cache(1)
def archive():
    try:return {s['id']:s['polygon'] for s in json.loads(Path('parcels.json').read_text())}
    except (OSError,ValueError,KeyError):return {}


def parcel(s):
    g=dict(revision=0,pin=observe(valid(s),'CRM pin',s['id']),boundary=None,source='Missing',verified=False)
    if s.get('polygon'):
        try:
            ring=legacy(s['polygon'])
            measured(json.dumps(ring))
            g.update(boundary=ring,source='BDA auction outline' if archive().get(s['id'])==s['polygon'] else 'CRM outline')
        except (ValueError,TypeError,IndexError):g.update(source='Invalid outline')
    return g


def measure_record(s,g):
    if g.get('boundary'):
        g.update(measured(json.dumps(g['boundary'])))
        try:g['difference']=round(100*(g['m2']/float(s['record'])-1),2)
        except (ZeroDivisionError,ValueError,TypeError,KeyError):g['difference']=None
    else:g['marker']=g.get('pin')
    return g


def photo(m,site_ids):
    ev=m.get('evidence') or {}
    uncertainty=m.get('accuracy')
    if isinstance(uncertainty,bool) or not isinstance(uncertainty,(float,int)) or not 0<uncertainty<=1000000:uncertainty=None
    listing=observe(valid(m),'Listing estimate',m['id'],uncertainty) if m.get('ref') else None
    upload=ev.get('device') if ev.get('locationMode')=='upload' else None
    display=ev.get('manual') or upload or ev.get('capture') or ev.get('device') or listing
    if not display and not ev:display=observe(valid(m),'Legacy estimate',m['id'],uncertainty)
    links={}
    k=m.get('site')
    if k in site_ids:
        links[k]=dict(status='confirmed' if m.get('manual') or not m.get('ref') else 'suggested',source='Import' if m.get('manual') else 'Legacy CRM ID',verified=False,
                      at=m.get('linkedAt'),revision=0,note='Explicit selection' if m.get('manual') else 'Legacy ID')
    for k in m.get('suggestions',[]):
        if k in site_ids and k not in links:
            links[k]=dict(status='suggested',source='Point in outline only',verified=False,revision=0)
    return dict(**ev,revision=0,listing=listing,display=deepcopy(display),links=links)


def project_photos(db,photos,site_ids,attest=True):
    records=geo_evidence.registry() if attest else {}
    saved=revisions(db,'photo')
    for m in photos:
        g=m['geo']=saved.get(m['id']) or photo(m,site_ids)
        if records:geo_evidence.apply(records,'photo',m['id'],g)
        m['sites']=[k for k,l in g['links'].items() if l['status']=='confirmed' and k in site_ids]
        if m['sites']:m['site']=m['sites'][0]
        elif m.get('site') in site_ids:m['site']='Pending-'+m['id'][:7]
        if g.get('display'):m.update(valid(g['display']))
        if m.get('ref'):m['date']=None


def decorate(db,sites,photos,attest=True):
    records=geo_evidence.registry() if attest else {}
    saved=revisions(db,'site')
    for s in sites:
        g=s['geo']=measure_record(s,saved.get(s['id']) or parcel(s))
        if records:geo_evidence.apply(records,'site',s['id'],g)
        if g.get('marker'):s.update(valid(g['marker']))
    project_photos(db,photos,{s['id'] for s in sites},attest)
    # Only two independent attestations allow a property position on a photo footer.
    pins={s['id']:s['geo']['pin'] for s in sites if (s['geo'].get('pin') or {}).get('verified')}
    for m in photos:
        g=m['geo']
        g['verifiedProperties']=[dict(id=k,**pins[k]) for k in m['sites'] if k in pins and g['links'][k].get('verified')]


def read(db,sites,attest=True):
    photos=[json.loads(m) for m, in db.execute("SELECT json_remove(meta,'$.regions','$.features') FROM photos")]
    decorate(db,sites,photos,attest)
    return sites,photos


def history(db,kind,key):
    if key not in revisions(db,kind):return []
    return [dict(revision=r,action=a,at=t,note=n,actor=u) for r,a,t,n,u in db.execute(
        'SELECT revision,action,at,note,actor FROM geo_history WHERE kind=? AND entity=? ORDER BY revision DESC',(kind,key))]


def review(db,sites,body,actor):
    kind,key,action=body['kind'],body['id'],body['action']
    if kind not in ('site','photo'):raise ValueError('Invalid review type')
    sites,photos=read(db,sites,attest=False)
    subject=next((r for r in (sites if kind=='site' else photos) if r['id']==key),None)
    if not subject:raise HTTPException(404,'Record unavailable')
    previous=subject['geo']
    if type(body.get('revision'))!=int or previous['revision']!=body['revision']:
        raise HTTPException(409,'Geography changed. Refresh and review again.')
    now=dt.datetime.now(dt.timezone.utc).isoformat()
    g=deepcopy(previous)
    rev=g['revision']+1
    field='pin' if kind=='site' else 'display'
    note=body.get('note','').strip()
    if len(note)>500:raise ValueError('Use at most 500 characters')
    warnings=[]
    targets={s['id']:s for s in sites}
    if action=='restore':
        target=body['target']
        if type(target)!=int or not 0<=target<rev-1:raise ValueError('Unknown earlier version')
        g=json.loads(db.execute('SELECT before_json FROM geo_history WHERE kind=? AND entity=? AND revision=?',
                                (kind,key,target+1)).fetchone()[0])
        if any(k not in targets and v['status']=='confirmed' for k,v in g.get('links',{}).items()):
            raise ValueError('A linked property no longer exists')
    elif action=='pin':
        g[field]=observe(point(body['lat'],body['lon']),'User-confirmed pin',note or key,confirmedAt=now)
        if kind=='photo':g['manual']=g[field]
    elif action=='boundary' and kind=='site':
        geometry(body['boundary'])
        g.update(boundary=dict(type=body['boundary']['type'],coordinates=body['boundary']['coordinates']),
                 source='User import' if body.get('imported') else 'User drawing',verified=False)
        if previous['boundary']:warnings.append('This will replace the displayed outline. The prior version is retained.')
    elif action=='link' and kind=='photo':
        k,status=body['site'],body['status']
        if k not in targets or status not in ('suggested','confirmed','rejected'):raise ValueError('Invalid link')
        if g['links'].get(k,{}).get('status')==status:raise ValueError('Duplicate association')
        g['links'][k]=dict(status=status,source='Manual review',verified=False,revision=rev,note=note,at=now)
        if status=='confirmed':
            if sum(v['status']=='confirmed' for v in g['links'].values())>1:warnings.append('Multiple parcels linked')
            b=targets[k]['geo']['boundary']
            if b and g.get('display') and not inside(geometry(b),g['display']):warnings.append('Photo point outside this parcel')
    else:raise ValueError('Unsupported review')
    start=previous.get(field) or previous.get('marker')
    end=g.get(field) or g.get('marker')
    moved=distance(start,end) if start and end else None
    if moved and moved>50000:warnings.append('Move exceeds 50 km. Check coordinate order and region.')
    if action=='pin' and moved and abs(end['lon'])<=90:
        if distance(start,point(end['lon'],end['lat']))<moved/10:warnings.append('Latitude and longitude may be reversed')
    if kind=='site':
        measure_record(subject,g)
        if g['boundary']:
            poly=geometry(g['boundary'])
            if end and not inside(poly,end):warnings.append('Pin outside outline. Parcel label stays inside.')
            if abs(g.get('difference') or 0)>10:warnings.append('Area differs from the record by over 10%')
            for s in sites:
                b=s['geo']['boundary']
                if s['id']!=key and b and poly.relate_pattern(geometry(b),'2********'):
                    warnings.append('Overlap with '+s['id'])
    if action=='pin' and kind=='photo' and g.get('capture'):warnings.append('Original camera GPS retained separately')
    linked=[p['id'] for p in photos if key in p['sites']] if kind=='site' else subject['sites']
    g['revision']=rev
    preview=dict(old=start,new=end,moved=moved,linked=linked,warnings=warnings,proposed=g)
    if body.get('confirm') is not True:return preview
    if warnings and body.get('ack') is not True:raise ValueError('Acknowledge the warnings first')
    db.execute(DDL)
    db.execute('INSERT INTO geo_history VALUES(?,?,?,?,?,?,?,?,?)',
               (kind,key,rev,action,json.dumps(previous),json.dumps(g),actor,now,note))
    return dict(saved=True,revision=rev)
