"""Run real conversation turns on generated CRM snapshots. No file-backed records."""
import random
import unittest
import uuid

import dialogue


def token():
    return uuid.uuid4().hex[:12]


class Inventory(unittest.TestCase):
    def setUp(self):
        self.thread=uuid.uuid4().hex
        self.name=' '.join([token(),token()])
        self.place=token()
        self.client=token()
        self.second=token()
        people=[dict(id=self.client,name=self.name,stage='Enquiry',notes='Review later'),
                dict(id=self.second,name=token(),stage='Rejected',notes='')]
        self.sites=[dict(id='LX-'+str(random.randrange(1000000,9999999)),number=str(200+i),
                         status=status,name=loc+' Layout, '+token(),record=str(size),area=size,
                         interests={self.client:'Enquiry',self.second:'Rejected'})
                    for i,(loc,size,status) in enumerate([(self.place,105,'Available'),
                        (self.place,125.5,'Available'),(self.place,160,'Reserved'),(token(),221,'Available')])]
        self.state=dict(clients=people,sites=self.sites,meetings=[],photos=[],projects=[],calendarChanges=[])
        self.keys=[t['id'] for t in self.sites]

    def ask(self,q):
        return dialogue.run(q,self.state,None,{'thread':self.thread},{},None)

    def test_location_area_and_multi_turn(self):
        for phrase in ('Which sites in {} are available?', 'Find vacant plots in {}',
                       'How many properties are still available in {}?'):
            self.assertEqual(self.ask(phrase.format(self.place))['sites'],self.keys[:2])
        self.assertEqual(self.ask('only those above 120 square metres')['sites'],self.keys[1:2])
        self.assertEqual(self.ask('who is interested in them?')['clients'],[self.client])
        self.sites[1]['revision']=2
        self.assertEqual(self.ask('which of those is largest?')['kind'],'clarify')

    def test_numbers_and_sizes(self):
        self.assertIn(f'{125.5/.09290304:,.2f}',self.ask('Area of site 201 in square feet')['text'])
        self.assertEqual(self.ask('Find vacant plots between 105 and 125.5 sqm')['sites'],self.keys[:2])
        self.assertEqual(self.ask('List available plots 1,200 sq ft or more')['sites'],[self.keys[1],self.keys[3]])
        self.assertEqual(self.ask('What is the average size of available plots in '+self.place)['sites'],self.keys[:2])
        self.assertIn('115.25',self.ask('average area of available plots in '+self.place)['text'])
        self.assertEqual(self.ask('Show sites between 300 and 200 square metres')['kind'],'clarify')
        self.sites[2]['number']='201'
        self.assertEqual(self.ask('Area of site 201')['kind'],'clarify')

    def test_current_links_and_completed_visits(self):
        self.assertEqual(self.ask(f'What sites did {self.name} reject?')['sites'],[])
        self.sites[1]['interests'][self.client]='Rejected'
        self.assertEqual(self.ask(f'What sites did {self.name} reject?')['sites'],self.keys[1:2])
        self.assertEqual(self.ask(f'Which sites does {self.name} like in {self.place}?')['sites'],[self.keys[0],self.keys[2]])
        event=dict(id=token(),title='Site visit',site=self.keys[0],client=self.second,time='2030-02-08T11:30')
        self.state['meetings'].append(event)
        self.assertEqual(self.ask('Who visited site 200?')['clients'],[])
        event['completed']='2030-02-08T12:30'
        self.assertEqual(self.ask('Who visited site 200?')['clients'],[self.second])
        self.assertEqual(self.ask('Who is interested in site 200?')['clients'],[self.client])
        self.assertEqual(self.ask('Who is interested in available plots in '+self.place)['clients'],[self.client])

    def test_new_records_and_live_changes(self):
        rng=random.Random(9458)
        for _ in range(15):
            name=' '.join([token(),token()])
            area=token()
            client=token()
            self.state['clients'].append(dict(id=client,name=name,stage='New',notes=''))
            site=dict(id='RX-'+str(rng.randrange(100000,999999)),number=token(),status='Available',
                      name=area+' Layout',record=rng.uniform(100,140),interests={client:'Confirmed'})
            self.sites.append(site)
            q=rng.choice(['Show available sites above 95 sqm in ','Which properties over 95 square metres are available in '])+area
            self.assertEqual(self.ask(q)['sites'],[site['id']])
            self.assertEqual(self.ask('Which plots did '+name+' like?')['sites'],[site['id']])
            site['record']=80
            self.assertEqual(self.ask(q)['sites'],[])
            site['record']=125
            site['status']='Sold'
            self.assertEqual(self.ask(q)['sites'],[])
            site['interests'].clear()
            self.assertEqual(self.ask('Which plots did '+name+' like?')['sites'],[])

    def test_no_guessed_references(self):
        for wording in ('sites in '+token(),'which clients are interested in plots in '+token(),
                        'which sites did '+token()+' '+token()+' reject?'):
            a=self.ask(wording)
            self.assertFalse(a.get('sites') or a.get('clients'))
        self.assertEqual(self.ask('Who legally owns '+self.keys[0])['kind'],'unavailable')
        self.state['clients'][1]['name']=self.name
        self.assertEqual(self.ask(self.name+' interested plots')['kind'],'clarify')

    def test_missing_evidence_and_negative_filters(self):
        self.sites[0]['interests'].clear()
        self.sites[1]['interests']={self.second:'Rejected'}
        for phrase in ('have no interested clients','are without interested buyers'):
            result=self.ask('Which sites in '+self.place+' '+phrase+'?')
            self.assertEqual(result['sites'],self.keys[:2])
        self.assertEqual(self.ask('Who did we show site 201 to?')['clients'],[])
        self.assertEqual(self.ask('Give me '+self.name+' contact details')['clients'],[self.client])
        for phrase in ('with a pool','with '+token(),'with road access'):
            result=self.ask('Find properties in '+self.place+' '+phrase)
            self.assertEqual(result['kind'],'clarify')
            self.assertFalse(result.get('sites'))
        self.assertIn('105.00',self.ask('What is the area of 200?')['text'])

    def test_saved_preferences_and_live_recommendations(self):
        pref=dict(locations=[],features=[],minArea=120,maxArea=130,budget=1000)
        self.state['preferences']={self.client:pref}
        self.assertIn('120',self.ask('What does '+self.name+' want?')['text'])
        q='Recommend sites for '+self.name
        result=self.ask(q)
        self.assertIn('Budget cannot be checked',result['text'])
        self.assertEqual(result['sites'],self.keys[1:2])
        pref.update(minArea=100,maxArea=110)
        self.assertEqual(self.ask(q)['sites'],self.keys[:1])
