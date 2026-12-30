"""Authenticated spatial tools. No provider requests during map navigation."""
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
import store
import geo_store
import geo_footer
from geo_core import geometry, metrics, distance, valid
from meeting_plans import principal

router=APIRouter(prefix='/api/geo')


def dataset():
    with store.lock:return geo_store.read(store.db,store.state()['sites'])


@router.get('/history')
def history(kind:str,id:str):
    with store.lock:return geo_store.history(store.db,kind,id)


@router.post('/review')
def review(body:dict):
    try:
        with store.lock,store.db:
            if body.get('confirm') is True:store.db.execute('BEGIN IMMEDIATE')
            return geo_store.review(store.db,store.state()['sites'],body,principal.get())
    except ValueError as e:raise HTTPException(422,str(e))
    except (TypeError,KeyError,IndexError,AttributeError,OverflowError):raise HTTPException(422,'Invalid geography')


@router.get('/footer/{key}')
def footer(key:str):
    m=next((m for m in dataset()[1] if m['id']==key),None)
    if not m:raise HTTPException(404,'Photo unavailable')
    try:return FileResponse(geo_footer.export(store.root,m),media_type='image/jpeg')
    except (ValueError,OSError):raise HTTPException(409,'Original unavailable or changed')


@router.post('/measure')
def measure(body:dict):
    try:
        if body.get('boundary'):return metrics(geometry(body['boundary']))
        pts=body['points']
        if not 2<=len(pts)<=5000 or not all(map(valid,pts)):raise ValueError()
        legs=[distance(a,b) for a,b in zip(pts,pts[1:])]
        return dict(metres=sum(legs),legs=legs)
    except (KeyError,ValueError,IndexError,TypeError,OverflowError):raise HTTPException(422,'Check coordinates and polygon intersections')
