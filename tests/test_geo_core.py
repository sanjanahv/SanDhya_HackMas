import io
import json
import sqlite3
import unittest
from PIL import Image
from fastapi import HTTPException
import geo_core as core
import geo_store
import geo_footer


def parcel():
    return dict(id='test',status='Available',lat=1,lon=1,record='1',
                polygon=[[.1,.1],[.1,2],[2,2],[2,.1]],interests={})


def sample():
    return dict(id='file',ref='listing',site='unknown',date='generated',lat=-1,lon=1)


class Core(unittest.TestCase):
    def test_upload_location_preserves_capture_and_recomputes_pin(self):
        camera=core.observe(dict(lat=4,lon=3),'EXIF GPS','original',3)
        def check(**values):
            raw=dict(id='image',evidence=dict(capture=camera,capturedAt=None,issues=[]))
            return core.combine(raw,values,[parcel()])
        device=dict(lat=1,lon=1,accuracy=8,at='2030-05-09T07:00:00Z')
        auto=check(locationMode='upload',device=device)
        self.assertIn('EXIF and device coordinates disagree',auto['evidence']['issues'])
        self.assertEqual(auto['suggestions'],['test'])
        self.assertEqual(auto['accuracy'],8)
        geo=geo_store.photo(auto,{'test'})
        self.assertEqual(geo['display'],geo['device'])
        self.assertEqual(geo['device']['observedAt'],device['at'])
        self.assertEqual(geo['capture'],camera)
        self.assertFalse(geo['display']['verified'])
        self.assertEqual(geo_store.photo(check(device=device),set())['display'],camera)
        manual=check(locationMode='manual',pin={'lat':1.1,'lon':1.2})
        self.assertEqual(manual['lat'],1.1)
        self.assertIsNone(manual['accuracy'])
        geo=geo_store.photo(manual,{'test'})
        self.assertEqual(geo['manual'],geo['display'])
        self.assertEqual(geo['capture'],camera)
        self.assertFalse(geo.get('device'))
        self.assertEqual(geo_store.photo(check(locationMode='manual'),set())['display'],camera)
        for values in (dict(locationMode='upload'),dict(locationMode='manual',device=device),
                       dict(locationMode='upload',pin=camera,device=device),
                       dict(locationMode='upload',device=dict(device,at='invalid')),
                       dict(locationMode='manual',pin=dict(lat=110,lon=10))):
            with self.assertRaises(ValueError):check(**values)

    def test_coordinates(self):
        self.assertEqual(core.axis([20,30,0],b'W',False),-20.5)
        self.assertEqual(core.axis(20.5,'S',True),-20.5)
        for args in [([1,60,0],'S',True),([1,1],'N',True),(3,'E',True)]:
            self.assertRaises(ValueError,core.axis,*args)
        for args in [(0,0),(91,20),(1,-181),(False,3),(1,float('nan'))]:
            self.assertRaises(ValueError,core.point,*args)

    def test_metadata(self):
        from PIL.TiffImagePlugin import IFDRational as R
        for fmt in ('JPEG','PNG'):
            for ref in ('S','W',None):
                raw=io.BytesIO()
                e=Image.Exif()
                if ref:
                    e[34853]={1:ref,2:(R(11),R(12),R(0)),3:'E',4:(R(10),R(0),R(0)),31:R(15)}
                    e[34665]={36867:'2001:01:01 01:01:01',36881:'+05:30'}
                Image.new('RGB',(10,10)).save(raw,format=fmt,exif=e)
                orig=raw.getvalue()
                with Image.open(io.BytesIO(orig)) as im:
                    result=core.extract(im,'file')
                if ref=='S':
                    self.assertEqual(result['capture']['lat'],-11.2)
                    self.assertEqual(result['capture']['accuracyM'],15)
                    self.assertEqual(result['offset'],'+05:30')
                    m=core.combine(dict(evidence=result),dict(device=dict(lat=3,lon=4,accuracy=75)),[parcel()])
                    self.assertGreaterEqual(len(result['issues']),2)
                    self.assertFalse(m['site'])
                else:
                    self.assertIsNone(result['capture'])
                    self.assertEqual(bool(ref),bool(result['issues']))
                self.assertEqual(orig,raw.getvalue())

    def test_geometry(self):
        g=core.legacy(parcel()['polygon'])
        g['coordinates'].append([[.5,.5],[1.5,.5],[1.5,1.5],[.5,1.5],[.5,.5]])
        poly=core.geometry(g)
        result=core.metrics(poly)
        self.assertFalse(core.inside(poly,result['center']))
        self.assertTrue(core.inside(poly,result['marker']))
        self.assertEqual(len(result['sides']),2)
        self.assertRaises(ValueError,core.geometry,core.legacy([[0,0],[2,2],[2,0],[0,2]]))
        self.assertRaises(ValueError,core.geometry,core.legacy([[1,1],[2,2],[2,2],[2,3]]))
        self.assertAlmostEqual(core.distance(dict(lat=0,lon=0),dict(lat=0,lon=1)),111319.49079,3)
        # WGS84 unit square at the equator, independent GeographicLib reference.
        square=core.legacy([[0,0],[1,0],[1,1],[0,1]])
        self.assertAlmostEqual(core.metrics(core.geometry(square))['m2'],12308778361.469,1)

    def test_revisions(self):
        with sqlite3.connect(':memory:') as db:
            db.execute('CREATE TABLE photos(meta TEXT)')
            for i in range(2):db.execute('INSERT INTO photos VALUES(?)',(json.dumps(dict(sample(),id=str(i))),))
            def act(**patch):
                return geo_store.review(db,[parcel(),dict(parcel(),id='also')],dict(
                    dict(kind='site',id='test',action='pin',revision=0,lat=3,lon=3),**patch),'tester')
            self.assertTrue(act()['warnings'])
            self.assertEqual(geo_store.revisions(db,'site'),{})
            self.assertRaises(ValueError,act,confirm=True)
            act(confirm=True,ack=True)
            self.assertRaises(HTTPException,act,confirm=True,ack=True)
            act(revision=1,action='restore',target=0,confirm=True,ack=True)
            self.assertEqual(geo_store.revisions(db,'site')['test']['pin']['lat'],1)
            ring=core.legacy([[1,1],[1,2],[2,1]])
            act(revision=2,action='boundary',boundary=ring,confirm=True,ack=True)
            act(revision=3,action='restore',target=2,confirm=True,ack=True)
            self.assertEqual(geo_store.revisions(db,'site')['test']['boundary'],core.legacy(parcel()['polygon']))
            link=dict(kind='photo',action='link',status='confirmed',confirm=True,ack=True)
            self.assertRaises(ValueError,act,**link,id='0',site='nonexistent')
            for key in ('0','1'):act(**link,id=key,site='test')
            act(**link,id='0',revision=1,site='also')
            self.assertRaises(ValueError,act,**link,id='0',revision=2,site='also')
            photos=geo_store.read(db,[parcel(),dict(parcel(),id='also')])[1]
            self.assertEqual([p['sites'] for p in photos],[['test','also'],['test']])
            self.assertNotIn('generated',str(geo_footer.lines(photos[0])))
            self.assertNotIn('1.000000',str(geo_footer.lines(photos[0])))
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')

    def test_geometry_estimates_and_time_separation(self):
        import math
        summary=core.circle_summary(dict(lat=45,lon=-12),1000)
        self.assertLess(abs(summary['m2']/(math.pi*10**6)-1),.0001)
        self.assertLess(abs(summary['perimeter']/(math.pi*2000)-1),.0001)
        self.assertRaises(ValueError,core.circle_summary,dict(lat=45,lon=-12),-1)
        data=dict(evidence=dict(capture=None,capturedAt=None,issues=[]))
        core.combine(data,dict(device=dict(lat=1,lon=1,accuracy=2,at='2025-01-01T10:03:00Z'),
                              cameraAt='2025-01-01T10:00:00Z'),[parcel()])
        self.assertTrue(any('minute' in issue for issue in data['evidence']['issues']))

    def test_footer_does_not_conflate_claims(self):
        m=dict(sample(),accuracy=31,city='City',state='State',country='Country')
        m['geo']=geo_store.photo(m,set())
        info=geo_footer.lines(m)
        self.assertTrue(any('31.0 m' in row for row in info))
        self.assertFalse(any('Verified property' in row for row in info))
        self.assertIn('City, State, Country',info)
        m['geo']['verifiedProperties']=[dict(id='fixture',lat=5,lon=6)]
        self.assertTrue(any('Verified property' in row and '5.000000' in row for row in geo_footer.lines(m)))
