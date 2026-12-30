"""WGS84 interchange. Only Leaflet and legacy rings use [lat, lon]."""
import math
import re
from numbers import Real
from pyproj import Geod
from shapely.geometry import Point, shape
from shapely.geometry.polygon import orient
from shapely.validation import explain_validity

EARTH=Geod(ellps='WGS84')
FT2=10.76391041671


def scalar(v):
    if isinstance(v,bool) or not isinstance(v,Real) or not math.isfinite(v):
        raise ValueError('Use finite numbers')
    return float(v)


def point(lat,lon,allow_zero=False):
    lat,lon=scalar(lat),scalar(lon)
    if abs(lat)>90 or abs(lon)>180 or (not allow_zero and lat==0 and lon==0):
        raise ValueError('Invalid latitude or longitude')
    return dict(lat=lat,lon=lon)


def valid(record):
    try:return point(record['lat'],record['lon'])
    except (KeyError,ValueError,TypeError):return None


def distance(a,b):
    return EARTH.inv(a['lon'],a['lat'],b['lon'],b['lat'])[2]


def circle_summary(centre,radius):
    """Sample a geodesic circle for display. Membership uses full geodesic distance."""
    r=scalar(radius)
    if not 0<r<=5000000:raise ValueError('Choose a radius from 0 to 5,000 km')
    origin=point(centre['lat'],centre['lon'],True)
    edge=[EARTH.fwd(origin['lon'],origin['lat'],az,r)[:2] for az in range(360)]
    area,perimeter=EARTH.polygon_area_perimeter(*zip(*edge))
    return dict(m2=abs(area),ft2=abs(area)*FT2,perimeter=perimeter,metres=r,
                edge=point(edge[90][1],edge[90][0],True))


def ring_coords(coords):
    if not isinstance(coords,(list,tuple)) or len(coords)<4 or coords[0]!=coords[-1]:
        raise ValueError('A ring needs three vertices and a closing point')
    out=[]
    for xy in coords:
        if not isinstance(xy,(list,tuple)) or len(xy)!=2:raise ValueError('Use longitude, latitude pairs')
        pt=point(xy[1],xy[0],True)
        out.append((pt['lon'],pt['lat']))
    if len(set(out[:-1]))!=len(out)-1:raise ValueError('Duplicate vertex')
    return out


def geometry(g):
    if not isinstance(g,dict) or 'crs' in g or g.get('type') not in ('Polygon','MultiPolygon'):
        raise ValueError('Use WGS84 GeoJSON Polygon or MultiPolygon')
    multi=g['type']=='MultiPolygon'
    polygons=g['coordinates'] if multi else [g['coordinates']]
    if not polygons or sum(len(r) for p in polygons for r in p)>5000:
        raise ValueError('Use 1 to 5,000 vertices')
    values=[[ring_coords(r) for r in p] for p in polygons]
    if not all(values):raise ValueError('Missing exterior ring')
    poly=shape(dict(type=g['type'],coordinates=values if multi else values[0]))
    if poly.is_empty or not poly.is_valid:raise ValueError('Invalid boundary: '+explain_validity(poly).split('[')[0])
    if poly.bounds[2]-poly.bounds[0]>180:raise ValueError('Split antimeridian parcels before import')
    return poly


def legacy(ring):
    pts=[[lon,lat] for lat,lon in ring]
    if pts and pts[0]!=pts[-1]:pts.append(pts[0])
    return dict(type='Polygon',coordinates=[pts])


def pieces(poly):
    return list(poly.geoms) if poly.geom_type=='MultiPolygon' else [poly]


def metrics(poly):
    area=perimeter=0.
    sides=[]
    for p in pieces(poly):
        amount=EARTH.geometry_area_perimeter(orient(p,sign=1))[0]
        area+=abs(amount)
        for ring in [p.exterior,*p.interiors]:
            xy=list(ring.coords)
            segments=[EARTH.inv(*a,*b)[2] for a,b in zip(xy,xy[1:])]
            sides.append([round(x,3) for x in segments])
            perimeter+=sum(segments)
    if area<=0:raise ValueError('Zero area')
    center=poly.centroid
    anchor=center if poly.contains(center) else poly.representative_point()
    if not poly.contains(anchor):raise ValueError('Cannot place an interior marker')
    return dict(m2=round(area,3),ft2=round(area*FT2,2),perimeter=round(perimeter,3),
                sides=sides,center=point(center.y,center.x,True),marker=point(anchor.y,anchor.x,True))


def inside(poly,pt):
    return bool(pt and poly.covers(Point(pt['lon'],pt['lat'])))


def observe(pt,source,ref,accuracy=None,**extra):
    if not pt:return None
    if accuracy is not None and not 0<scalar(accuracy)<=1000000:raise ValueError('Invalid reported accuracy')
    return dict(**point(pt['lat'],pt['lon']),crs='EPSG:4326',source=source,reference=ref,
                accuracyM=accuracy,verified=False,verifiedAt=None,method=None,**extra)


def axis(raw,hem,lat):
    if isinstance(hem,bytes):hem=hem.decode('ascii').strip('\x00')
    if hem not in (('N','S') if lat else ('E','W')):raise ValueError('Hemisphere required')
    parts=list(raw) if isinstance(raw,(list,tuple)) else [raw]
    if len(parts) not in (1,3):raise ValueError('Incomplete DMS')
    vals=[float(v) for v in parts]
    if any(not math.isfinite(v) or v<0 for v in vals) or any(v>=60 for v in vals[1:]):
        raise ValueError('Invalid DMS')
    return sum(v/(60**i) for i,v in enumerate(vals))*(-1 if hem in ('S','W') else 1)


def extract(image,key):
    result=dict(capture=None,capturedAt=None,offset=None,issues=[])
    try:
        tags=image.getexif()
        extra=tags.get_ifd(34665)
        time=extra.get(36867) or tags.get(36867)
        offset=extra.get(36881) or tags.get(36881)
        if isinstance(time,str) and re.fullmatch(r'\d{4}:\d\d:\d\d \d\d:\d\d:\d\d',time):
            import datetime as dt
            result['capturedAt']=dt.datetime.strptime(time,'%Y:%m:%d %H:%M:%S').isoformat()
        if isinstance(offset,str) and re.fullmatch(r'[+-]\d\d:\d\d',offset):result['offset']=offset
    except Exception:
        result['issues'].append('Malformed capture date or EXIF')
    try:
        gps=image.getexif().get_ifd(34853)
        if gps:
            pt=point(axis(gps[2],gps[1],True),axis(gps[4],gps[3],False))
            fix=result['capture']=observe(pt,'Original EXIF GPS',key)
            if gps.get(31) is not None:
                accuracy=scalar(float(gps[31]))
                if 0<accuracy<=1000000:fix['accuracyM']=accuracy
                else:result['issues'].append('Invalid GPS accuracy')
            if gps.get(6) is not None:
                fix['altitudeM']=scalar(float(gps[6]))*(-1 if gps.get(5) in (1,b'\x01') else 1)
            if gps.get(17) is not None:
                direction=scalar(float(gps[17]))
                if 0<=direction<360:fix['direction']=direction
    except Exception:result['issues'].append('Malformed GPS metadata')
    return result


def device_info(body):
    if not body:return None
    raw=body.get('device')
    if not raw:return None
    return observe(raw,'Device GPS','One-time browser fix',raw.get('accuracy'),observedAt=str(raw.get('at',''))[:40])


def combine(checked,body,sites):
    evidence=checked['evidence']
    mode=body.get('locationMode')
    if mode not in (None,'upload','manual'):
        raise ValueError('Unknown upload location mode')
    if mode=='manual' and body.get('device'):
        raise ValueError('Manual entry cannot include a device reading')
    device=device_info(body)
    if mode=='upload':
        if not device or body.get('pin'):
            raise ValueError('Upload location requires a device reading only')
        import datetime as dt
        observed=dt.datetime.fromisoformat(device['observedAt'])
        if observed.tzinfo is None:
            raise ValueError('Device timestamp requires a timezone')
        device.update(source='Upload location',reference='Device at upload')
    if mode:evidence['locationMode']=mode
    if device:evidence['device']=device
    capture=evidence['capture']
    manual=observe(body.get('pin'),'User-confirmed pin','Import')
    if manual:evidence['manual']=manual
    if capture and device and distance(capture,device)>max(25,(device['accuracyM'] or 0)+(capture['accuracyM'] or 0)):
        evidence['issues'].append('EXIF and device coordinates disagree')
    if not evidence['capturedAt'] and body.get('cameraAt'):
        import datetime as dt
        t=dt.datetime.fromisoformat(body['cameraAt'])
        if t.tzinfo is None:raise ValueError('Camera time requires a timezone')
        evidence['cameraAt']=t.isoformat()
        if device and device.get('observedAt'):
            observed=dt.datetime.fromisoformat(device['observedAt'])
            if observed.tzinfo is None or abs((t-observed).total_seconds())>60:
                evidence['issues'].append('Device fix more than a minute from capture')
    fix=manual or (device if mode=='upload' else capture or device)
    suggested=[]
    if fix:
        if device and device!=fix and (device.get('accuracyM') or 0)>50:evidence['issues'].append('Low device GPS accuracy')
        if (fix.get('accuracyM') or 0)>50:evidence['issues'].append('Low GPS accuracy')
        anchors=[valid(s) for s in sites if valid(s)]
        if anchors and any(min(distance(p,a) for a in anchors)>50000 for p in (capture,device,manual) if p):
            evidence['issues'].append('Outside the project region')
        for s in sites:
            try:
                poly=geometry(s['geo']['boundary']) if s.get('geo',{}).get('boundary') else geometry(legacy(s['polygon']))
                if inside(poly,fix):suggested.append(s['id'])
            except (KeyError,ValueError,TypeError):pass
    checked.update(site='',suggestions=suggested,lat=fix and fix['lat'],lon=fix and fix['lon'],
                   accuracy=fix and fix['accuracyM'],origin=fix['source'] if fix else 'No GPS',
                   date=evidence['capturedAt'] or evidence.get('cameraAt'))
    return checked
