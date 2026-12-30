"""No default routing service. An explicit request may use an operator-owned OSRM."""
import os
import time
import threading
from functools import lru_cache
from urllib.parse import urlparse
import requests
from geo_core import distance, point, valid, scalar

guard=threading.Lock()


@lru_cache(32)
def road(url,mode,coords,bucket):
    try:
        res=requests.get(url.rstrip('/')+'/route/v1/'+mode+'/'+coords,
            params={'overview':'full','geometries':'geojson'},timeout=(2,5),allow_redirects=False)
        res.raise_for_status()
        route=res.json()['routes'][0]
        path=[point(y,x,True) for x,y in route['geometry']['coordinates']]
        seconds,metres=scalar(route['duration']),scalar(route['distance'])
        if min(seconds,metres)<0 or len(path)<2:return None
        return dict(path=path,metres=metres,seconds=seconds,mode=mode,source='OSRM')
    except (requests.RequestException,ValueError,KeyError,IndexError,TypeError):return None


def plan(stops,order=False,keep_end=False,mode=None):
    if not 2<=len(stops)<=25 or not all(valid(p) for p in stops):raise ValueError('Choose 2–25 valid stops')
    items=stops[:]
    arranged=[items.pop(0)]
    end=items.pop() if keep_end else None
    while items:
        n=min(range(len(items)),key=lambda i:distance(arranged[-1],items[i])) if order else 0
        arranged.append(items.pop(n))
    if end:arranged.append(end)
    legs=[distance(a,b) for a,b in zip(arranged,arranged[1:])]
    result=dict(stops=arranged,legs=legs,metres=sum(legs),heuristic=order,road=None,
                message='Straight-line only. Road routing unavailable or not requested.')
    if mode in ('driving','walking'):
        url=os.getenv('FLOW_OSRM_'+mode.upper(),'')
        parsed=urlparse(url)
        if parsed.scheme=='https' or (parsed.scheme=='http' and parsed.hostname in ('localhost','127.0.0.1','::1')):
            coords=';'.join(f"{p['lon']},{p['lat']}" for p in arranged)
            with guard:result['road']=road(url,mode,coords,int(time.monotonic()/60))
            if result['road']:result['message']='OSRM '+mode+' estimate. Traffic not included.'
    return result
