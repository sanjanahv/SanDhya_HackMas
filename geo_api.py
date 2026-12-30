"""Authenticated spatial tools. No provider requests during map navigation."""
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
import store
import geo_store
import geo_footer
from geo_core import geometry, metrics, distance, valid, circle_summary, point
from geo_areas import upload_label
from meeting_plans import principal

router=APIRouter(prefix='/api/geo')


def dataset():
    with store.lock:return geo_store.read(store.db,store.state()['sites'])


@router.post('/upload-locality')
def upload_locality(body:dict):
    try:
        fix = point(body['lat'], body['lon'])
    except (KeyError, ValueError, TypeError):
        raise HTTPException(422, 'Invalid device coordinates')
    return dict(label=upload_label(fix))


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
        if body.get('circle'):return circle_summary(body['circle']['point'],body['circle']['radius'])
        pts=body['points']
        if not 2<=len(pts)<=5000 or not all(map(valid,pts)):raise ValueError()
        legs=[distance(a,b) for a,b in zip(pts,pts[1:])]
        if body.get('shape')=='circle':return dict(**circle_summary(pts[0],legs[0]),legs=legs)
        return dict(metres=sum(legs),legs=legs)
    except (KeyError,ValueError,IndexError,TypeError,OverflowError):raise HTTPException(422,'Check coordinates and polygon intersections')


@router.post('/{tool}')
def spatial(tool:str,body:dict):
    import geo_search as geo
    from geo_routes import plan
    try:
        with store.lock:
            sites=store.state()['sites']
            geo_store.decorate(store.db,sites,[])
        places=geo.catalog()
        if tool=='search':return dict(results=geo.query(sites,body,places))
        if tool=='nearby':
            pt=valid(body)
            if not pt:raise ValueError('Select a valid point')
            return dict(places=places.nearby(pt),categories=sorted(places.categories))
        if tool=='lookup':return geo.lookup(body['text'],sites,places)
        if tool=='route':
            points={s['id']:dict(**geo.position(s),id=s['id']) for s in sites if geo.position(s)}
            stops=[points[k] for k in body['ids']]
            if body.get('start'):stops.insert(0,valid(body['start']))
            if body.get('end'):stops.append(valid(body['end']))
            return plan(stops,body.get('optimize') is True,body.get('keepEnd') or bool(body.get('end')),body.get('mode'))
        raise HTTPException(404)
    except ValueError as e:raise HTTPException(422,str(e))
    except (TypeError,KeyError,IndexError,AttributeError,OverflowError):raise HTTPException(422,'Invalid spatial query')
