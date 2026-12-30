"""Offline named road corridors from an OSM Overpass out geom export."""
import json
import os
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
from geo_core import EARTH, distance, valid


def key(name):
    words = re.sub(r'[.,]', '', name.casefold()).split()
    if words:
        words[-1] = {'rd': 'road', 'st': 'street', 'ave': 'avenue',
                     'hwy': 'highway', 'blvd': 'boulevard'}.get(words[-1], words[-1])
    return ' '.join(words)


def convert(data):
    if data.get('remark'):
        raise ValueError('Incomplete road export')
    ways = []
    for obj in data['elements']:
        tags = obj.get('tags', {})
        name = tags.get('name', '').strip()
        if obj['type'] != 'way' or not name or not tags.get('highway'):
            continue
        aliases = {v.strip() for k in ('alt_name', 'official_name', 'loc_name', 'name:en', 'name:kn', 'name:hi')
                   for v in tags.get(k, '').split(';') if v.strip()}
        points = obj.get('geometry', [])
        if len(points) >= 2 and all(valid(p) for p in points):
            ways.append([name, sorted(aliases), [[p['lon'], p['lat']] for p in points]])
    if not ways:
        raise ValueError('No named road geometry')
    return dict(timestamp=data['osm3s']['timestamp_osm_base'], ways=ways)


class Roads:
    def __init__(self, data):
        self.timestamp = data['timestamp']
        self.names = {}
        self.aliases = {}
        self.spellings = {}
        self.lines = {}
        for name, aliases, line in data['ways']:
            k = key(name)
            self.names.setdefault(k, name)
            for alias in aliases:
                self.aliases.setdefault(key(alias), set()).add(k)
                self.spellings.setdefault(key(alias), alias)
            self.lines.setdefault(k, []).append(line)

    def resolve(self, text):
        k = key(text)
        if k in self.names:
            return self.names[k]
        options = self.aliases.get(k, set())
        if len(options) > 1:
            # A continuous road can change official names along the way.
            # Only combine differently named parts if their OSM vertices meet.
            vertices = {n: {tuple(p) for line in self.lines[n] for p in line} for n in options}
            joined = vertices.pop(min(vertices))
            while vertices:
                adjacent = next((n for n, pts in vertices.items() if not joined.isdisjoint(pts)), None)
                if adjacent is None:
                    raise ValueError('Several roads use that name. Specify one of ' +
                                     ', '.join(sorted(self.names[v] for v in options)[:5]) + '.')
                joined.update(vertices.pop(adjacent))
        return self.spellings.get(k)

    def segments(self, name):
        resolved = self.resolve(name)
        if not resolved:
            raise ValueError('Road geometry unavailable. Refresh the search.')
        k = key(resolved)
        parts = [k] if k in self.lines else sorted(self.aliases[k])
        # Never join unrelated ends of separate ways or opposite carriageways.
        spans = [(a,b,self.names[n]) for n in parts for line in self.lines[n]
                 for a,b in zip(line,line[1:])]
        return np.array([(a,b) for a,b,_ in spans],dtype=float), [n for _,_,n in spans]

    def nearest(self, pin, name, segments):
        # Project short OSM segments into a pin-centred azimuthal equidistant
        # plane, then measure to the closest interpolated point on WGS84.
        segments, labels = segments
        lon, lat = segments.reshape(-1, 2).T
        az, _, dist = EARTH.inv(np.full_like(lon, pin['lon']), np.full_like(lat, pin['lat']), lon, lat)
        az = np.radians(az)
        xy = np.stack((dist*np.sin(az), dist*np.cos(az)), axis=1).reshape(-1, 2, 2)
        start = xy[:, 0]
        delta = xy[:, 1] - start
        frac = np.clip(-(start*delta).sum(1) / np.maximum((delta*delta).sum(1), 1e-12), 0, 1)
        i = np.argmin(((start + frac[:, None]*delta)**2).sum(1))
        a, b = segments[i]
        bearing, _, length = EARTH.inv(*a, *b)
        x, y, _ = EARTH.fwd(*a, bearing, length*frac[i])
        place = dict(name=labels[i], lat=y, lon=x, source='OpenStreetMap', timestamp=self.timestamp,
                     category='road', method='Nearest mapped road segment')
        return distance(pin, place), place


@lru_cache(1)
def _load(path, version):
    return Roads(json.loads(path.read_bytes()))


def roads():
    path = Path(os.getenv('FLOW_ROADS', 'geo-data/roads.json'))
    try:
        return _load(path, path.stat().st_mtime_ns)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None


if __name__ == '__main__':
    import sys
    output = Path('geo-data/roads.json')
    result = convert(json.loads(Path(sys.argv[1]).read_bytes()))
    output.parent.mkdir(exist_ok=True)
    # Do not replace an existing offline database implicitly.
    with output.open('x', encoding='utf8') as f:
        json.dump(result, f, ensure_ascii=False, separators=(',', ':'))
    print(len(result['ways']), 'ways imported', result['timestamp'])
