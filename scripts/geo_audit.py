"""Read-only evidence audit. Only the ignored private output directory is writable."""
from pathlib import Path
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
import sqlite3
import zipfile
from defusedxml import ElementTree
from PIL import Image, ImageOps
from shapely.geometry import Point, Polygon
from shapely.validation import explain_validity
from pyproj import Geod

ROOT = Path(__file__).resolve().parents[1]
GEOD = Geod(ellps="WGS84")


def area(poly):
    return abs(GEOD.geometry_area_perimeter(poly)[0])


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def metadata(path):
    with Image.open(path) as image:
        ex = image.getexif()
        tags = ex.get_ifd(34665)
        gps = ex.get_ifd(34853)
        def coord(i):
            v = sum(float(x)/60**j for j,x in enumerate(gps[i]))
            return v*(-1 if gps[i-1] in ('S','W') else 1)
        try:
            point = [coord(2),coord(4)] if gps else None
        except (ValueError,TypeError,KeyError,ZeroDivisionError):
            point='malformed'
        thumb = ImageOps.exif_transpose(image).convert('L').resize((9,8))
        px=list(thumb.get_flattened_data() if hasattr(thumb,'get_flattened_data') else thumb.getdata())
        dh=sum((px[y*9+x]>px[y*9+x+1])<<(y*8+x) for y in range(8) for x in range(8))
        return dict(gps=point,altitude=gps.get(6),altitudeRef=gps.get(5),accuracy=gps.get(31),
                    time=tags.get(36867) or ex.get(306),offset=tags.get(36881),size=image.size,
                    fingerprint=dh,exifFields=sorted(ex.keys()),gpsFields=sorted(gps.keys()))


def run():
    private=ROOT/'tmp/geo-private'
    private.mkdir(exist_ok=True,parents=True)
    assert private.resolve().is_relative_to((ROOT/'tmp').resolve())
    paths=[p for d in ('storage','Geotagged','test-data','models') for p in (ROOT/d).rglob('*') if p.is_file()]
    paths += [ROOT/f for f in ('bda.kmz','Location-audit.csv','manifest.json','parcels.json','locator.json')]
    inventory={p.relative_to(ROOT).as_posix():digest(p) for p in paths}
    dest=ROOT/'tmp/phase4-inventory.json'
    if not dest.exists():
        with dest.open('x') as f:json.dump(inventory,f)
    assert inventory==json.loads(dest.read_text()), 'Preservation inventory mismatch'
    src=ROOT/'storage/flow.db'
    if Path(str(src)+'-wal').exists():
        raise RuntimeError('Use a checkpointed, idle data directory for a byte comparison')
    db=sqlite3.connect(src.as_uri()+'?mode=ro&immutable=1',uri=True)
    assert db.execute('pragma integrity_check').fetchone()==('ok',)
    state=json.loads(db.execute('select content from state').fetchone()[0])
    photos=[json.loads(m) for m, in db.execute('select meta from photos')]
    db.close()
    with zipfile.ZipFile(ROOT/'bda.kmz') as z:
        xml=ElementTree.fromstring(z.read('kmz.kml'))
    layers={}
    for obj in xml.findall('.//{*}Placemark'):
        attrs={v.get('name'):v.text for v in obj.findall('.//{*}SimpleData')}
        coords=[[float(x) for x in pair.split(',')[:2]] for pair in obj.find('.//{*}coordinates').text.split()]
        layers[attrs['Sl. No.'].lstrip('0')]=(attrs,Polygon(coords))
    properties={}
    polys={}
    for s in state['sites']:
        key=s['id']
        attrs,original=layers.get(key.split('-')[-1].lstrip('0'),({},None))
        p=Polygon([(lon,lat) for lat,lon in s['polygon']])
        polys[key]=p
        size=area(p)
        properties[key]=dict(s,reason=explain_validity(p),valid=p.is_valid and not p.is_empty,
            boundary='Auction outline, unverified',attributes=attrs,kmzMatch=original is not None and p.equals(original),
            centroid=list(p.centroid.coords)[0][::-1],computedM2=size,
            mismatch=abs(size/float(s['record'])-1)>.10 if float(s['record'])>0 else None,
            interior=p.contains(Point(s['lon'],s['lat'])),
            photos=[x['id'] for x in photos if x['site']==key])
    overlap=[]
    for i,(k,p) in enumerate(polys.items()):
        for l,q in list(polys.items())[:i]:
            if p.is_valid and q.is_valid and p.intersects(q):
                size=area(p.intersection(q))
                if size>.01:overlap.append([k,l,size])
    manifest={r['file']:r for r in json.loads((ROOT/'manifest.json').read_text(encoding='utf8'))}
    with (ROOT/'Location-audit.csv').open(encoding='utf-8-sig') as f:
        audit={r['file']:r for r in csv.DictReader(f)}
    report=[]
    for m in photos:
        name=m['file']
        raw=ROOT/'test-data'/name
        tagged=ROOT/'Geotagged'/name
        md=metadata(raw)
        water=metadata(tagged)
        src=manifest.get(name,{})
        row=audit.get(name,{})
        x,y=m.get('lat'),m.get('lon')
        hit=[k for k,p in polys.items() if x is not None and p.covers(Point(y,x))]
        conflict=any(src.get(k)!=m.get(k) for k in ('lat','lon','file','ref'))
        if row and x is not None:
            conflict |= abs(float(row['latitude'])-x)>.00001 or abs(float(row['longitude'])-y)>.00001
        if isinstance(md['gps'],list) and x is not None:
            a,b=md['gps']
            conflict |= GEOD.inv(y,x,b,a)[2]>max(100,float(md['accuracy'] or 0))
        status='conflicting evidence' if conflict else 'approximate' if x is not None else 'insufficient'
        with Image.open(raw) as im,Image.open(tagged) as out:
            footer=(out.height/out.width) - (im.height/im.width)
            strip=out.crop((0,int(out.height*.80),out.width,out.height))
            strip.thumbnail((360,98))
            strip.save(private/(m['id']+'-footer.png'))
        report.append(dict(id=m['id'],filename=name,original=md,generated=water,footerHeightRatio=footer,
            identicalOriginal=digest(raw)==m['id']==digest(ROOT/'storage'/m['id']),
            sameTagged=digest(tagged)==digest(ROOT/'storage'/(m['id']+'.jpg')),
            listing=src,csv=row,display=[x,y],label=m.get('address'),locality=m.get('area'),site=m.get('site'),
            source=m.get('origin'),demoReferences=m.get('demoReference'),verifiedParcel=False,
            contains=hit,outsideLinked=(m['site'] not in hit) if m['site'] in polys else None,
            status=status,road='unknown, no road classification evidence'))
    duplicate=Counter(tuple(m['display']) for m in report)
    near=[[u['id'],v['id']] for i,u in enumerate(report) for v in report[:i]
          if (u['original']['fingerprint']^v['original']['fingerprint']).bit_count()<=3]
    stats=dict(files=len(inventory),photos=len(report),properties=len(properties),clients=len(state['clients']),
        meetings=len(state['meetings']),status=Counter(r['status'] for r in report),
        exif=sum(bool(r['original']['gps']) for r in report),times=sum(bool(r['original']['time']) for r in report),
        verifiedLinks=sum(r['verifiedParcel'] for r in report),contained=sum(bool(r['contains']) for r in report),
        outsideLinked=sum(r['outsideLinked'] is True for r in report),
        originalsMatched=sum(r['identicalOriginal'] for r in report),taggedMatched=sum(r['sameTagged'] for r in report),
        uniquePins=len(duplicate),duplicateGroups=sum(v>1 for v in duplicate.values()),
        repeatedImages=len(report)-len({r['id'] for r in report}),nearPairs=len(near),
        mapped=sum(r['kmzMatch'] for r in properties.values()),valid=sum(r['valid'] for r in properties.values()),
        interior=sum(r['interior'] for r in properties.values()),overlapPairs=len(overlap),
        areaFlags=sum(r['mismatch'] is True for r in properties.values()),
        duplicateSitePins=len(properties)-len({(s['lat'],s['lon']) for s in properties.values()}))
    (private/'audit.json').write_text(json.dumps(dict(summary=stats,properties=properties,photos=report,
             overlaps=overlap,possibleDuplicates=near),indent=2,default=str,ensure_ascii=False),encoding='utf8')
    print(json.dumps(stats))


if __name__=='__main__':
    run()
