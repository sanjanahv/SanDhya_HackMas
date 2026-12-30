"""Convert an authorized local Overpass JSON response without network access."""
import json
import sys
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from geo_core import valid


def convert(data):
    timestamp=data['osm3s']['timestamp_osm_base']
    for obj in data['elements']:
        tags=obj.get('tags',{})
        pt=valid(obj.get('center',obj))
        if not pt or not tags.get('name'):continue
        category=next((tags[k] for k in ('amenity','shop','water','leisure','railway','highway','place') if k in tags),None)
        if tags.get('railway')=='station':
            category='metro' if tags.get('station')=='subway' or tags.get('subway')=='yes' else 'railway'
        if category in ('trunk','motorway'):category='highway'
        if category in ('primary','secondary'):category='road'
        if category:
            yield dict(**pt,category=category,name=tags['name'],source='OpenStreetMap',
                       aliases=[tags[k] for k in ('name:kn','name:hi','name:en','alt_name') if k in tags],
                       reference=obj['type']+'/'+str(obj['id']),timestamp=timestamp,
                       method='Bounding box centre' if 'center' in obj else 'Node')


if __name__=='__main__':
    rows=list(convert(json.loads(Path(sys.argv[1]).read_bytes())))
    if not rows:raise ValueError('No named locations')
    path=Path('geo-data/landmarks.json')
    path.parent.mkdir(exist_ok=True)
    path.with_suffix('.tmp').write_text(json.dumps(rows),encoding='utf8')
    path.with_suffix('.tmp').replace(path)
    print(len(rows),Counter(row['category'] for row in rows))
