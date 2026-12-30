"""Local conversion only. Review one exported geometry at a time in Map tools."""
import json
import sys
import zipfile
from pathlib import Path
from defusedxml import ElementTree as ET
from pyproj import CRS, Transformer
from shapely.geometry import shape, mapping
from shapely.ops import transform
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from geo_core import geometry


def polygons(path):
    ext=path.suffix.lower()
    if ext=='.shp':
        import shapefile
        crs=CRS.from_wkt(path.with_suffix('.prj').read_text())
        convert=Transformer.from_crs(crs,4326,always_xy=True)
        with shapefile.Reader(str(path)) as reader:
            for row in reader.iterShapes():
                yield mapping(transform(convert.transform,shape(row.__geo_interface__)))
    elif ext in ('.kml','.kmz'):
        if ext=='.kmz':
            with zipfile.ZipFile(path) as z:
                docs=[i for i in z.infolist() if i.filename.lower().endswith('.kml')]
                if len(docs)!=1 or docs[0].file_size>20_000_000:raise ValueError('Expected one KML under 20 MB')
                xml=z.read(docs[0])
        else:xml=path.read_bytes()
        for mark in ET.fromstring(xml).findall('.//{*}Placemark'):
            polys=[]
            for poly in mark.findall('.//{*}Polygon'):
                rings=[]
                for tag in ('outerBoundaryIs','innerBoundaryIs'):
                    for node in poly.findall('./{*}'+tag+'/{*}LinearRing/{*}coordinates'):
                        rings.append([list(map(float,p.split(',')[:2])) for p in node.text.split()])
                polys.append(rings)
            if polys:yield dict(type='MultiPolygon',coordinates=polys)
    else:
        data=json.loads(path.read_text(encoding='utf-8-sig'))
        if 'crs' in data:raise ValueError('Explicitly convert coordinates to WGS84 first')
        for f in data.get('features',[data]):yield f.get('geometry',f)


if __name__=='__main__':
    folder=Path('geo-data/imports')
    folder.mkdir(parents=True,exist_ok=True)
    items=[mapping(geometry(g)) for g in polygons(Path(sys.argv[1]))]
    for i,item in enumerate(items):
        with (folder/f'outline-{i+1}.geojson').open('x') as f:json.dump(item,f)
    print(len(items),'validated shapes for manual review. No automatic assignment.')
