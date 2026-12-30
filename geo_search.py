"""Offline indexes. Bounding rectangles only prune, WGS84 distances decide."""
from functools import lru_cache
import json
import math
import os
from pathlib import Path
from shapely import STRtree, Point, box
from geo_core import distance, point, valid, geometry, inside, scalar
from geo_roads import roads
from geo_areas import areas


def position(s):
    return valid(s.get('geo',{}).get('pin')) or valid(s)


def radius(value):
    v=scalar(value)
    if not 0<v<=20050000:raise ValueError('Invalid radius')
    return v


def default_radius():
    return radius(float(os.getenv('FLOW_NEAR_METRES','2000')))


class Index:
    def __init__(self,rows):
        self.rows=[r for r in rows if valid(r)]
        self.tree=STRtree([Point(r['lon'],r['lat']) for r in self.rows])

    def window(self,pt,metres):
        x,y=pt['lon'],pt['lat']
        dy=metres/110000+1e-9
        high=abs(y)+dy
        dx=180 if high>=90 else min(180,dy/math.cos(math.radians(high)))
        for off in (0,360,-360):
            if x+off-dx>180 or x+off+dx< -180:continue
            for i in self.tree.query(box(x+off-dx,y-dy,x+off+dx,y+dy)):
                yield self.rows[i]

    def nearest(self,pt):
        if not self.rows:return None
        seed=self.rows[self.tree.nearest(Point(pt['lon'],pt['lat']))]
        bound=distance(pt,seed)
        return min(((distance(pt,p),p) for p in self.window(pt,bound)),key=lambda pair:pair[0],default=(bound,seed))


class Catalog:
    def __init__(self,rows):
        self.categories={}
        self.names={}
        for r in rows:
            if not (valid(r) and r.get('name') and r.get('source') and r.get('timestamp') and r.get('category')):continue
            self.categories.setdefault(r['category'],[]).append(r)
            for name in set([r['name'],*r.get('aliases',[])]):self.names.setdefault(name.casefold(),[]).append(r)
        self.categories={k:Index(v) for k,v in self.categories.items()}

    def nearby(self,pt):
        result=[]
        for k,index in self.categories.items():
            d,r=index.nearest(pt)
            result.append(dict(**r,metres=d))
        return sorted(result,key=lambda r:r['metres'])


@lru_cache(2)
def load(path,version):
    return Catalog(json.loads(path.read_bytes()))


def catalog():
    path=Path(os.getenv('FLOW_LANDMARKS','geo-data/landmarks.json'))
    try:return load(path,path.stat().st_mtime_ns)
    except (OSError,ValueError,TypeError,AttributeError,KeyError):return Catalog([])


@lru_cache(3)
def locations(key):
    return Index([dict(id=k,lat=y,lon=x) for k,y,x in key])


def query(sites,filters,places=None):
    places=places or catalog()
    conditions=filters.get('conditions',[])
    if len(conditions)>8:raise ValueError('Use up to eight distance filters')
    ids=set(filters['ids']) if 'ids' in filters else None
    region=geometry(filters['region']) if filters.get('region') else None
    points={s['id']:pt for s in sites if (pt:=position(s))}
    index=locations(tuple((k,p['lat'],p['lon']) for k,p in points.items()))
    allowed=set(points)
    if region:
        allowed&={index.rows[i]['id'] for i in index.tree.query(region,predicate='covers')}
    tests=[]
    for c in conditions:
        category=c.get('category')
        anchor=valid(c.get('point'))
        if c.get('site'):
            anchor=points.get(c['site'])
            if not anchor:raise ValueError('Missing reference property')
        r=radius(c['radius']) if 'radius' in c else None
        road = c.get('road')
        corridor = None
        if road:
            network = roads()
            if not network or not isinstance(road,str) or category or anchor:
                raise ValueError('Choose one mapped road for this condition.')
            corridor = network, road, network.segments(road)
        elif category:
            if category not in places.categories:raise ValueError('No local coverage for '+str(category)[:50]+'. This does not establish absence.')
        elif not anchor:raise ValueError('Select a valid location')
        elif r and not c.get('away'):allowed&={p['id'] for p in index.window(anchor,r)}
        tests.append((category,anchor,r,c.get('away'),corridor))
    results=[]
    for s in sites:
        k=s['id']
        if k not in allowed or ids is not None and k not in ids or k==filters.get('exclude'):continue
        if filters.get('status') and s.get('status')!=filters['status']:continue
        if filters.get('excludeSold') and s.get('status')=='Sold':continue
        if filters.get('verified') and not (s.get('geo',{}).get('pin') or {}).get('verified'):continue
        if filters.get('interest') and filters['interest'] not in s.get('interests',{}).values():continue
        if filters.get('client') and s.get('interests',{}).get(filters['client']) not in ('Enquiry','Continue meeting','Confirmed'):continue
        if filters.get('minArea') and float(s.get('record') or 0)<scalar(filters['minArea']):continue
        pt=points[k]
        distances=[]
        for category,anchor,r,away,corridor in tests:
            if corridor:
                network,road,segments=corridor
                d,p=network.nearest(pt,road,segments)
            elif category:d,p=places.categories[category].nearest(pt)
            else:d,p=distance(pt,anchor),anchor
            if r is not None and (d<=r)==bool(away):break
            distances.append(dict(metres=d,place=p))
        else:results.append(dict(id=k,distances=distances))
    return sorted(results,key=lambda x:sum(d['metres'] for d in x['distances']))


def lookup(text,sites,places):
    """Deliberately local, no implicit remote address lookup or reverse geocoding."""
    term=text.strip().casefold()
    if len(term)<3:return []
    directory=areas()
    rows=directory.lookup(term) if directory else []
    rows+=[dict(name=s['id']+' · '+s['name'],source='Property pin',**position(s)) for s in sites
          if position(s) and term in (s['id']+' '+s['name']).casefold()]
    for name,items in places.names.items():
        if term in name:rows.extend(items)
        if len(rows)>=30:break
    return rows[:30]
