"""Explicit client preferences and evidence-based property suggestions."""
import json,re,unicodedata
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,ConfigDict,Field
import store
from app_clock import local_now
from report_trends import FEATURES
router=APIRouter(prefix='/api/clients')

class BatchLink(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    site:str
    photos:dict[str,int]
    confirm:bool=False
    ack:bool=False

@router.post('/photo-assignment')
def batch_link(body:BatchLink):
    import geo_store
    from meeting_plans import principal
    if not 1<=len(body.photos)<=50 or any(v<0 for v in body.photos.values()):raise HTTPException(422,'Select 1–50 photos with current revisions')
    try:
        with store.lock,store.db:
            store.db.execute('BEGIN IMMEDIATE')
            sites=store.state()['sites'];previews=[]
            for key,revision in body.photos.items():
                request=dict(kind='photo',id=key,revision=revision,action='link',site=body.site,status='confirmed',note='Reviewed batch assignment')
                preview=geo_store.review(store.db,sites,request,principal.get())
                previews.append(dict(id=key,**preview))
            if body.confirm:
                if any(p['warnings'] for p in previews) and not body.ack:raise HTTPException(422,'Review and acknowledge all warnings')
                for key,revision in body.photos.items():
                    geo_store.review(store.db,sites,dict(kind='photo',id=key,revision=revision,action='link',site=body.site,status='confirmed',note='Reviewed batch assignment',confirm=True,ack=body.ack),principal.get())
            return dict(saved=body.confirm,previews=previews)
    except (ValueError,TypeError,KeyError) as e:raise HTTPException(422,str(e))

def install():
    with store.lock,store.db:
        store.db.execute('CREATE TABLE IF NOT EXISTS client_preferences(id TEXT PRIMARY KEY,revision INTEGER,payload TEXT)')
        store.db.execute('CREATE TABLE IF NOT EXISTS client_preference_history(seq INTEGER PRIMARY KEY,id TEXT,at TEXT,before_json TEXT,after_json TEXT)')

class Preferences(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True,allow_inf_nan=False)
    revision:int=Field(default=0,ge=0)
    locations:list[str]=Field(default_factory=list,max_length=50)
    features:list[str]=Field(default_factory=list,max_length=10)
    minArea:float|None=Field(default=None,ge=0)
    maxArea:float|None=Field(default=None,ge=0)
    budget:float|None=Field(default=None,ge=0)

def normalized(v):return ' '.join(unicodedata.normalize('NFKC',v or '').casefold().split())

def duplicates(row,clients):
    phone=lambda v:re.sub(r'\D','',v or '')
    matches=[]
    for c in clients:
        if c['id']==row.get('id'):continue
        reasons=[]
        if normalized(row.get('email')) and normalized(row['email'])==normalized(c.get('email')):reasons.append('Same email')
        if len(phone(row.get('phone')))>=7 and phone(row['phone'])==phone(c.get('phone')):reasons.append('Same phone')
        if normalized(row.get('name')) and normalized(row['name'])==normalized(c.get('name')):reasons.append('Same name')
        if reasons:matches.append(dict(id=c['id'],name=c['name'],reasons=reasons))
    return matches

@router.post('/duplicates')
def check_duplicates(body:dict):
    if set(body)-{'id','name','phone','email'} or any(not isinstance(v,str) or len(v)>500 for v in body.values()):raise HTTPException(422,'Invalid contact details')
    with store.lock:return duplicates(body,store.state()['clients'])

@router.post('/{id}/preferences')
def save_preferences(id:str,body:Preferences):
    if body.minArea is not None and body.maxArea is not None and body.minArea>body.maxArea:raise HTTPException(422,'Minimum area exceeds maximum')
    if set(body.features)-set(FEATURES):raise HTTPException(422,'Unknown feature')
    with store.lock,store.db:
        store.db.execute('BEGIN IMMEDIATE')
        state=store.state()
        if not any(c['id']==id for c in state['clients']):raise HTTPException(404,'Client not found')
        if set(body.locations)-{s['name'] for s in state['sites']}:raise HTTPException(422,'Unknown location')
        old=store.db.execute('SELECT revision,payload FROM client_preferences WHERE id=?',(id,)).fetchone()
        if (old[0] if old else 0)!=body.revision:raise HTTPException(409,'Preferences changed. Reload and review.')
        data=body.model_dump();data['revision']+=1
        payload=json.dumps(data)
        store.db.execute('INSERT OR REPLACE INTO client_preferences VALUES(?,?,?)',(id,data['revision'],payload))
        store.db.execute('INSERT INTO client_preference_history(id,at,before_json,after_json) VALUES(?,?,?,?)',(id,local_now().isoformat(),old[1] if old else '{}',payload))
    return data

@router.get('/{id}/workspace')
def workspace(id:str):
    from server import get
    with store.lock:
        state=get();client=next((c for c in state['clients'] if c['id']==id),None)
        if not client:raise HTTPException(404,'Client not found')
        saved=store.db.execute('SELECT payload FROM client_preferences WHERE id=?',(id,)).fetchone()
        preferences=json.loads(saved[0]) if saved else Preferences().model_dump()
        facts={k:json.loads(v) for k,v in store.db.execute('SELECT id,payload FROM inventory_reviews')}
        history=[dict(at=at,action='Preferences updated',record=id) for at, in store.db.execute('SELECT at FROM client_preference_history WHERE id=? ORDER BY seq DESC LIMIT 100',(id,))]
        for kind,key,at,a,b in store.db.execute("SELECT kind,record_id,at,before_json,after_json FROM activity WHERE kind IN ('sites','meetings') ORDER BY seq DESC"):
            before=json.loads(a or '{}') or {};after=json.loads(b or '{}') or {}
            if any(v.get('client')==id or id in (v.get('interests') or {}) for v in (before,after)):
                history.append(dict(at=at,action=kind+' '+('deleted' if not after else 'created' if not before else 'updated'),record=key))
            if len(history)>=200:break
    return dict(preferences=preferences,features=FEATURES,locations=sorted({t['name'] for t in state['sites']}),duplicates=duplicates(client,state['clients']),recommendations=suggestions(state["sites"],preferences,facts),history=sorted(history,key=lambda h:h['at'],reverse=True)[:100])


def suggestions(sites,preferences,facts):
    results=[]
    has_preferences=any(preferences[k] for k in ('locations','features')) or any(preferences[k] is not None for k in ('minArea','maxArea','budget'))
    if has_preferences:
        for t in sites:
            if t['status']!='Available':continue
            if preferences['locations'] and t['name'] not in preferences['locations']:continue
            area=t.get('area');reasons=[];unknown=[]
            if preferences['locations']:reasons.append('Preferred location')
            if preferences['minArea'] is not None or preferences['maxArea'] is not None:
                if not isinstance(area,(int,float)):unknown.append('Area unavailable')
                elif (preferences['minArea'] is not None and area<preferences['minArea']) or (preferences['maxArea'] is not None and area>preferences['maxArea']):continue
                else:reasons.append('Area within requested range')
            f=facts.get(t['id'],{})
            if preferences['features']:
                if not f.get('reviewed'):unknown.append('Features unverified')
                elif not set(preferences['features'])<=set(f['features']):continue
                else:reasons.append('Verified requested features')
            if preferences['budget'] is not None:unknown.append('Budget cannot be checked without verified price')
            results.append(dict(id=t['id'],reasons=reasons,unknown=unknown))
    return sorted(results,key=lambda t:(len(t['unknown']),-len(t['reasons']),t['id']))
