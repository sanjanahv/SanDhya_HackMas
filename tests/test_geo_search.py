import unittest
import os
import random
import uuid
from unittest.mock import patch
import requests
import geo_dialogue
from geo_routes import plan,road
from geo_search import Catalog,query
from geo_core import legacy
from meeting_plans import Memory


class Search(unittest.TestCase):
    def setUp(self):
        self.layout=uuid.uuid4().hex
        self.client=uuid.uuid4().hex
        self.x=random.uniform(-130,130)
        self.y=random.uniform(-60,60)
        self.sites=[dict(id=str(uuid.uuid4()),name=self.layout,lat=self.y,lon=self.x+x,
                    interests={self.client:'Enquiry'},status='Sold' if i==3 else 'Available',record=50+i)
                    for i,x in enumerate([.001,.004,.008,.1])]
        self.landmarks=[dict(name=uuid.uuid4().hex,category=k,lat=self.y,lon=self.x,source='fixture',timestamp='test')
                        for k in ('metro','school','hospital')]
        self.s=dict(sites=self.sites,clients=[dict(id=self.client,name=uuid.uuid4().hex)],photos=[])
        self.memory=Memory()
        self.p=dict(lat=self.y,lon=self.x)
        self.local=Catalog(self.landmarks)

    def ask(self,q,**ctx):
        with patch.object(geo_dialogue,'catalog',return_value=self.local):
            a=geo_dialogue.route(q,self.s,self.memory,{'geo':ctx})
            self.assertTrue(a,q)
            return a

    def test_search(self):
        filters=dict(conditions=[dict(point=self.p,radius=1000)],excludeSold=True)
        self.assertEqual(len(query(self.sites,filters,self.local)),3)
        self.sites[0].update(status='Sold')
        self.assertEqual(len(query(self.sites,filters,self.local)),2)
        self.sites[1].update(lon=self.x+1)
        self.assertEqual(len(query(self.sites,filters,self.local)),1)
        self.sites[1].update(lon=self.sites[2]['lon'])
        self.assertEqual(len(query(self.sites,filters,self.local)),2)
        self.assertFalse(query(self.sites,dict(verified=True),self.local))
        self.assertEqual(len(query(self.sites,dict(minArea=53),self.local)),1)
        self.assertEqual(len(query(self.sites,dict(interest='Enquiry'),self.local)),4)
        y,x=self.y,self.x
        area=legacy([[y-.1,x],[y+.1,x],[y+.1,x+.01],[y-.1,x+.01]])
        self.assertEqual(len(self.ask('Search the visible map area',region=area)['sites']),3)
        self.assertEqual(len(self.ask('Show properties in my selected map area',region=area)['sites']),3)

    def test_language(self):
        for q in ('Show plots within one kilometre of a metro station','ಮೆಟ್ರೋ ನಿಲ್ದಾಣದ ಹತ್ತಿರ ಇರುವ ಸೈಟ್‌ಗಳನ್ನು ತೋರಿಸಿ',
                  'मेट्रो स्टेशन के पास वाले प्लॉट दिखाओ','Metro station hatra iro sites torisu',
                  'Metro station ke paas wale plots dikhao','available plots metro ke paas dikhao',
                  'Show plots near both a hospital and a metro station','Show plots within 0.6 miles of a hospital',
                  'Find sites within one thousand metres of a school'):
            self.assertEqual(len(self.ask(q)['sites']),3,q)
        self.assertEqual(self.ask('Find sites near unknownlandmark')['kind'],'clarify')
        self.assertEqual(self.ask('Find sites near a highway')['kind'],'clarify')
        self.assertEqual(self.ask('Find plots near my current location')['kind'],'clarify')
        self.assertEqual(len(self.ask('Find plots near my current location',current=self.p)['sites']),3)
        self.assertEqual(len(self.ask('Find sites near '+self.landmarks[1]['name'])['sites']),3)
        self.local=Catalog(self.landmarks+[self.landmarks[1]])
        self.assertEqual(self.ask('Find sites near '+self.landmarks[1]['name'])['kind'],'clarify')

    def test_conversation(self):
        self.assertEqual(len(self.ask('Show sites in '+self.layout)['sites']),4)
        self.assertEqual(len(self.ask('Only show available ones')['sites']),3)
        self.assertEqual(self.ask('Which is closest to a school?')['sites'],[self.sites[0]['id']])
        self.assertFalse(self.ask('Show its photographs')['photos'])
        self.s['photos']=[dict(id='new',sites=[self.sites[0]['id']])]
        self.assertEqual(self.ask('Show its photographs')['photos'][0]['id'],'new')
        self.assertEqual(self.ask('Who is interested in it?')['clients'],[self.client])
        self.assertIn('straight-line',self.ask('How far is it from the previous property?')['text'])
        self.assertEqual(len(self.ask('Plan a visit to the first three')['geographic']['route']['stops']),3)
        self.assertEqual(self.ask('Show me another one nearby')['sites'],[self.sites[1]['id']])
        self.assertEqual(len(self.ask('Exclude properties outside two kilometres')['sites']),1)
        self.assertIn('matching',self.ask('Explain why this property was selected')['text'])

    def test_unrelated_count_does_not_borrow_map_focus(self):
        self.assertIsNone(geo_dialogue.route('How many clients are there?',self.s,self.memory,dict(site=self.sites[0]['id'])))

    def test_live_constraints(self):
        # Same two records and same language. A status change must be visible on a follow-up.
        first=self.ask('Show available plots near a school')
        self.assertEqual(len(first['sites']),3)
        self.sites[0]['status']='Sold'
        narrowed=self.ask('Only those within two kilometres')
        self.assertEqual(len(narrowed['sites']),2)
        self.assertNotIn(self.sites[0]['id'],narrowed['sites'])
        self.assertFalse(self.ask('Show sites with verified locations')['sites'])
        self.assertFalse(self.ask('Only available ones')['sites'])
        self.assertFalse(self.ask('Show available sites near a school',results=[])['geographic'].get('route'))
        self.assertFalse(self.ask('Only available ones',results=[])['sites'])

    def test_viewport_and_drawn_area(self):
        y,x=self.y,self.x
        inside=legacy([[y-.1,x],[y+.1,x],[y+.1,x+.01],[y-.1,x+.01]])
        outside=legacy([[y-.1,x-.1],[y+.1,x-.1],[y+.1,x],[y-.1,x]])
        context=dict(region=outside,viewport=inside,filters=dict(status='Available',minArea=51))
        self.assertEqual(len(self.ask('Search the visible map area',**context)['sites']),2)
        self.assertFalse(self.ask('Search the drawn region',**context)['sites'])
        # A locality filter must not become a distance anchor when a school is the target.
        self.sites[1]['name']=uuid.uuid4().hex
        a=self.ask('Show available properties in '+self.layout+' near a school')
        self.assertEqual(set(a['sites']),{self.sites[0]['id'],self.sites[2]['id']})

    def test_reference_updates_and_device_forget(self):
        ref=self.sites[0]
        self.assertEqual(len(self.ask('Find sites within one kilometre of this property',selected=ref['id'])['sites']),2)
        ref['lon']+=2
        self.assertFalse(self.ask('Only ones within one kilometre')['sites'])
        self.ask('Show sites within two kilometres of my current location',current=self.p)
        self.assertNotIn('point',self.memory.geo['conditions'][0])
        self.assertEqual(self.ask('Only ones within one kilometre')['kind'],'clarify')

    def test_no_provider(self):
        stops=[self.p,self.sites[0]]
        for exc in [requests.Timeout(),requests.HTTPError('expired')]:
            road.cache_clear()
            with patch.dict(os.environ,FLOW_OSRM_DRIVING='https://example.invalid'),patch('geo_routes.requests.get',side_effect=exc) as request:
                for _ in range(2):
                    a=plan(stops,mode='driving')
                    self.assertTrue(a['metres']>0 and not a['road'])
                self.assertEqual(request.call_count,1)
        with patch('geo_routes.requests.get') as get,patch.dict(os.environ,FLOW_OSRM_WALKING='https://example.invalid'):
            get.return_value.json.return_value={'routes':[dict(duration=12,distance=50,geometry=dict(coordinates=[[1,2],[3,4]]))]}
            self.assertEqual(plan(stops,mode='walking')['road']['seconds'],12)
