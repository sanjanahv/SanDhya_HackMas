"""Local named place points from an OpenStreetMap Overpass node export."""
from collections import defaultdict
from difflib import get_close_matches
from functools import lru_cache
import json
import os
from pathlib import Path
import re

from geo_core import valid, distance
from nlp_entities import fold


def key(text):
    return fold(text).replace(' ', '')


class Areas:
    def __init__(self, data):
        self.names = defaultdict(dict)
        self.places = []
        if data.get('remark'):
            raise ValueError('Incomplete area export')
        timestamp = data['osm3s']['timestamp_osm_base']
        for node in data['elements']:
            tags = node.get('tags', {})
            pt = valid(node)
            if node.get('type') != 'node' or not pt or not tags.get('name') or not tags.get('place'):
                continue
            item = dict(**pt, name=tags['name'], category=tags['place'], source='OpenStreetMap',
                        method='Locality point', reference='node/'+str(node['id']), timestamp=timestamp)
            self.places.append(item)
            for field in ('name', 'alt_name', 'official_name', 'loc_name', 'short_name', 'name:en', 'name:kn', 'name:hi'):
                for alias in tags.get(field, '').split(';'):
                    if key(alias):
                        self.names[key(alias)][node['id']] = item

    def nearby(self, point):
        # Locality nodes are approximate centres, never street addresses.
        metres, name = min(((distance(point, place), place['name']) for place in self.places),
                           default=(float('inf'), ''))
        return 'Near ' + name if metres <= 1000 else ''

    def find(self, text):
        matches = list(self.names.get(key(text), {}).values())
        if not matches and len(key(text))>=3:
            matches = list(self.names.get(key(text)+'layout', {}).values())
        # A larger administrative locality and a smaller neighbourhood may
        # share a name. State the reference type used in the answer.
        if len(matches) > 1:
            broad = [r for r in matches if r['category'] in ('suburb','town','city')]
            if len(broad) == 1 and all(r in broad or r['category'] in ('neighbourhood','quarter') for r in matches):
                return broad[0]
            raise ValueError('Several localities share that name. Choose the correct point in Map tools.')
        return matches[0] if matches else None

    def suggest(self, text):
        options = get_close_matches(key(text), self.names, n=3, cutoff=.84)
        return list(dict.fromkeys(next(iter(self.names[k].values()))['name'] for k in options))

    def lookup(self, text):
        term = key(text)
        if not term:return []
        results = dict(self.names.get(term, {}))
        for k, items in self.names.items():
            if term in k:results.update(items)
            if len(results)>=15:break
        return list(results.values())[:15]


@lru_cache(1)
def _load(path, version):
    return Areas(json.loads(path.read_bytes()))


def areas():
    path = Path(os.getenv('FLOW_AREAS', 'geo-data/areas.json'))
    try:
        return _load(path, path.stat().st_mtime_ns)
    except (OSError, TypeError, AttributeError, KeyError, ValueError):
        return None


def upload_label(point):
    catalog = areas()
    return (catalog.nearby(point) if catalog else '') or 'Device location'


def destination(q, distance):
    """Isolate the reference without removing a road name, block or stage."""
    q = re.sub(r'\b(?:within|under|up to)\s+'+distance.pattern+r'(?:\s+(?:of|from))?', 'near', q)
    match = re.search(r'\b(?:near(?:by)?|around|next to|close to|closest to|nearest to|from)\s+(.+)', q)
    if not match and re.search(r'\b(?:closest|nearest)\b', q):
        match = re.search(r'\bto\s+(.+)', q)
    if not match:return ''
    text = re.sub(r'^(?:the area of |area of |the )', '', match[1]).strip(' ,')
    text = re.sub(r'\s+(?:near|only|please|on (?:the )?map)$', '', text)
    text = re.sub(r'\s+(?:that are |which are )?(?:available|sold|reserved)(?: only)?$', '', text)
    text = re.sub(r'\s+(?:area|locality|neighbou?rhood|vicinity)$', '', text)
    return text.strip(' ,')
