from shapely.geometry import Polygon
import json,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
src=Path('bda.kmz')
if not src.exists():src.write_bytes(Path('tmp/plots/sites.kmz').read_bytes())
doc=ET.fromstring(zipfile.ZipFile(src).read('kmz.kml'))
sites=[]
for p in doc.findall('.//{*}Placemark'):
 d={n.attrib['name']:n.text for n in p.findall('.//{*}SimpleData')}
 a=[[float(x) for x in pair.split(',')[:2]][::-1] for pair in p.find('.//{*}coordinates').text.split()]
 g=Polygon(a)
 if not g.is_valid or not g.area:continue
 pt=g.centroid if g.contains(g.centroid) else g.representative_point()
 assert g.contains(pt)
 lat,lon=pt.coords[0]
 area=g.area*110610*108480
 sites.append(dict(id='BDA-'+d['Sl. No.'].zfill(3),number=d['Site No.'],name=d['Village Na'],lat=lat,lon=lon,polygon=a,area=round(area,1),record=d['Area in Sq'],status='Available',client=''))
sites.sort(key=lambda s:('Visvesvaraya' not in s['name'],s['id']))
print(len(sites),[(s['id'],s['name'],s['number'],round(s['lat'],6),round(s['lon'],6)) for s in sites if 'Visvesvaraya' in s['name']])
Path('parcels.json').write_text(json.dumps(sites,indent=2))
