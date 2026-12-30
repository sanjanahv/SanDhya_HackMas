"""Controlled benchmark on isolated, randomized locations. No network or CRM imports."""
import math
import json
import time
import statistics
import random
import sqlite3
import sys
import uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from geo_core import distance, legacy, geometry, metrics, inside
from geo_search import query, Catalog, Index, catalog
import geo_store


def run():
    rng=random.Random(2026)
    empty=Catalog([])
    for n in [100,1000,5000,10000]:
        # Along the equator, true length is angle times the ellipsoid semi-major axis.
        origin=dict(lat=0,lon=rng.uniform(10,130))
        sites=[dict(id=str(i),lat=0,lon=origin['lon']+rng.uniform(-.2,.2)) for i in range(n)]
        oracle=sorted((6378137*math.radians(abs(s['lon']-origin['lon'])),s['id']) for s in sites)
        def search(r):return query(sites,dict(conditions=[dict(point=origin,radius=r)]),empty)
        start=time.perf_counter()
        search(1000)
        cold=time.perf_counter()-start
        runs=[]
        for _ in range(25):
            r=rng.uniform(300,5000)
            expected=[k for d,k in oracle if d<=r]
            start=time.perf_counter()
            rows=search(r)
            runs.append((time.perf_counter()-start)*1000)
            assert expected==[s['id'] for s in rows]
        print(json.dumps(dict(n=n,passed=25,precision=1,recall=1,coldMs=round(cold*1000,1),
              medianMs=round(statistics.median(runs),1),p95Ms=round(sorted(runs)[23],1))))
    fixtures=[dict(lat=rng.uniform(-89,89),lon=rng.uniform(-180,180)) for _ in range(600)]
    index=Index(fixtures)
    for _ in range(100):
        p=dict(lat=rng.uniform(-89,89),lon=rng.uniform(-180,180))
        assert index.nearest(p)[0]==min(distance(p,q) for q in fixtures)
    print('100/100 nearest vs exhaustive WGS84 search')
    for _ in range(100):
        x,y=rng.uniform(-150,150),rng.uniform(-70,70)
        ring=legacy([[y,x],[y,x+1],[y+.1,x+1],[y+.1,x+.1],[y+1,x+.1],[y+1,x]])
        shape=geometry(ring)
        assert inside(shape,metrics(shape)['marker'])
        for _ in range(10):
            dx,dy=rng.random(),rng.random()
            assert inside(shape,dict(lat=y+dy,lon=x+dx))==(dx<.1 or dy<.1)
    print('100/100 irregular markers, 1000/1000 analytical containment')
    for _ in range(25):
        db=sqlite3.connect(':memory:')
        db.execute('CREATE TABLE photos(meta TEXT)')
        key=uuid.uuid4().hex
        db.execute('INSERT INTO photos VALUES (?)',(json.dumps(dict(id=key)),))
        site=dict(id=uuid.uuid4().hex,lat=1,lon=1,status='Sold')
        for i in range(2):
            with db:
                geo_store.review(db,[site.copy()],dict(action='link' if i==0 else 'restore',kind='photo',id=key,
                    site=site['id'],revision=i,status='confirmed',target=0,confirm=True,ack=True),'fixture')
            assert geo_store.read(db,[site.copy()])[1][0]['sites']==([site['id']] if not i else [])
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        db.close()
    print('25/25 history migrations, explicit links and restores. No inferred links.')
    places=catalog()
    print('Local feature categories',len(places.categories),'features',sum(len(v.rows) for v in places.categories.values()))


if __name__=='__main__':run()
