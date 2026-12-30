import unittest
import os
import random
import uuid
from unittest.mock import patch
import requests
import geo_dialogue
from geo_roads import Roads,convert
from geo_areas import Areas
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

    def test_spoken_photo_references(self):
        from visual_search import parse
        for clue in ('bus', 'purple canopy', 'wooden fence', uuid.uuid4().hex):
            for form in ('Show me your photo with a {} in it.',
                         'Find the image I uploaded with a {} on it.',
                         'Show the uploaded photograph featuring a {}.',
                         'Show the pictures that we just uploaded showing a {} in them.',
                         'Find our pictures showing a {} in them'):
                self.assertEqual(parse(form.format(clue)).required, [[clue]])
        self.assertEqual(parse('photos with a car beside a gate').relations, [('beside','car','gate')])

    def test_uploaded_visual_scope(self):
        from visual_search import rank
        label = uuid.uuid4().hex
        rows = [(dict(id=uuid.uuid4().hex, ref=ref, objects=[label]), []) for ref in (None, 'listing')]
        with patch('vision.similarity',side_effect=RuntimeError):
            result = rank('Find the picture I uploaded showing a '+label, rows)
        self.assertEqual([r['id'] for r in result], [rows[0][0]['id']])

    def test_plot_scene_vs_map(self):
        from visual_search import parse
        for clue,ending in [('black tank','near it'),('yellow van','next to it'),('purple canopy','nearby')]:
            prompt=f'find me plot which had a {clue} {ending}'
            self.assertIsNone(geo_dialogue.route(prompt,self.s,self.memory,{'geo':{'results':[]}}))
            self.assertEqual(parse(prompt).required,[[clue]])
        self.assertEqual(parse('red truck near a blue gate').relations,[('near','red truck','blue gate')])
        self.assertTrue(self.ask('Show plots with a hospital near it').get('spatial'))
        self.assertTrue(self.ask('Show plots within 500 metres of a school').get('spatial'))

    def test_showing_requires_evidence(self):
        from visual_search import client_scene,scene_clients,parse
        q='What was the name of the client we showed a plot with a yellow van near it?'
        self.assertEqual(parse(client_scene(q)).required,[['yellow van']])
        k=self.sites[0]['id']
        p=dict(id=uuid.uuid4().hex,demoReference=True,referenceClients=[self.client])
        out=dict(text='',sites=[k],photos=[dict(id=p['id'])])
        e=dict(site=k,title='Site visit',client=self.client)
        self.s['meetings']=[e]
        scene_clients(out,[p],self.s)
        self.assertEqual(out['clients'],[])
        self.assertIn('Demo references only',out['text'])
        e['completed']='recorded'
        out['text']=''
        scene_clients(out,[p],self.s)
        self.assertEqual(out['clients'],[self.client])
        self.assertIn(self.s['clients'][0]['name'],out['text'])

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

    def test_near_named_area(self):
        name='North '+uuid.uuid4().hex[:8]
        alias=uuid.uuid4().hex[:8]+' Layout'
        node=dict(type='node',id=1,**self.p,tags=dict(place='suburb',name=name,alt_name=alias))
        def source(*rows):
            return Areas(dict(osm3s=dict(timestamp_osm_base='fixture'),elements=rows))
        self.assertEqual(source(node).nearby(self.p),'Near '+name)
        self.assertEqual(source(node).nearby(dict(lat=self.y+1,lon=self.x)),'')
        self.assertEqual(source().nearby(self.p),'')
        with patch('geo_dialogue.areas',return_value=source(node)):
            for prompt in [f'Show me out plots near "{name}" area',
                           f'Show our properties around “{alias}” locality',
                           'Sites close to '+alias.split()[0],
                           'Show me plots near '+name.replace(' ','')]:
                result=self.ask(prompt)
                self.assertEqual(result['sites'],[r['id'] for r in self.sites[:3]],prompt)
                self.assertEqual(result['geographic']['conditions'][0]['point']['name'],name)
            self.assertEqual(self.ask('Show 2 closest sites to '+name)['sites'],[r['id'] for r in self.sites[:2]])
            self.assertFalse(self.ask('Show plots within 10 metres of '+name)['sites'])
            self.sites[0]['status']='Reserved'
            self.assertEqual(self.ask(f'Show available plots near "{name}" area')['sites'],
                             [r['id'] for r in self.sites[1:3]])
            self.assertEqual(self.ask('Show me plots near '+uuid.uuid4().hex+' area')['kind'],'clarify')
            for t in self.sites:t['lon']+=.3
            result=self.ask('Show available plots near '+name)
            self.assertIn('closest alternative',result['text'])
            self.assertEqual(result['sites'],[self.sites[1]['id']])
            self.assertFalse(self.ask('Show available plots within 2 km of '+name)['sites'])
        with patch('geo_dialogue.areas',return_value=source(node,dict(node,id=2,lon=self.x+.2))):
            self.assertEqual(self.ask('Show plots near '+name)['kind'],'clarify')

    def test_named_corridor(self):
        base=uuid.uuid4().hex
        title=base+' Avenue'
        alias=uuid.uuid4().hex+' Road'
        def segment(name,x,bottom,top):
            return dict(type='way',tags=dict(name=name,highway='primary',alt_name=alias),
                        geometry=[dict(lat=self.y+y,lon=self.x+x) for y in (bottom,top)])
        def network(*ways):
            return Roads(convert(dict(osm3s=dict(timestamp_osm_base='fixture'),elements=ways)))
        a=segment(title,0,-.05,.05)
        b=segment(uuid.uuid4().hex+' Street',0,.05,.08)
        db=network(a,b)
        with patch('geo_dialogue.roads',return_value=db),patch('geo_search.roads',return_value=db):
            # A road through the middle is close even if the endpoints are far away.
            query_text='Show me a plot near '+alias+'.'
            reply=self.ask(query_text)
            self.assertEqual(reply['sites'],[self.sites[0]['id']])
            self.assertLess(reply['geographic']['results'][0]['distances'][0]['metres'],120)
            self.assertEqual(len(self.ask('Find plots within 1 km of '+alias[:-4]+'Rd.')['sites']),3)
            self.sites[0]['status']='Sold'
            self.assertEqual(self.ask('Find an available plot near '+title)['sites'],[self.sites[1]['id']])
            self.sites[1]['lon']+=1
            self.assertEqual(self.ask('Show available plots along '+title)['sites'],[self.sites[2]['id']])
            self.sites[2]['lon']+=1
            distant=self.ask('Find available plots near '+alias)
            self.assertIn('closest alternative',distant['text'])
            self.assertEqual(len(distant['sites']),1)
            self.assertFalse(self.ask('Find available plots within 2 km of '+title)['sites'])
            self.assertEqual(self.ask('Show a plot near '+uuid.uuid4().hex+' Road')['kind'],'clarify')
        with patch('geo_dialogue.roads',return_value=network(a,segment(b['tags']['name'],.1,.05,.08))):
            self.assertEqual(self.ask(query_text)['kind'],'clarify')
        with patch('geo_dialogue.roads',return_value=None):
            self.assertEqual(self.ask(query_text)['kind'],'clarify')

    def test_client_and_area_constraints_use_same_spatial_results(self):
        a=self.ask('Which clients are interested in available sites above 51 sqm within 1 km of a school?')
        self.assertEqual(a['sites'],[self.sites[2]['id']])
        self.assertEqual(a['clients'],[self.client])
        self.sites[2]['interests'][self.client]='Rejected'
        b=self.ask('Which clients are interested in available plots over 550 square feet near a school?')
        self.assertEqual(b['sites'],a['sites'])
        self.assertEqual(b['clients'],[])

    def test_separate_ways_are_not_joined(self):
        name=uuid.uuid4().hex+' Street'
        lines=[[[self.x,self.y+i], [self.x,self.y+2*i]] for i in (-.05,.05)]
        db=Roads(dict(timestamp='fixture',ways=[[name,[],line] for line in lines]))
        distance,_=db.nearest(self.p,name,db.segments(name))
        self.assertGreater(distance,5000)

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
