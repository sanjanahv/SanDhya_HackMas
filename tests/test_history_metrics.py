import unittest
from datetime import date
from business_history import historical

class Coverage(unittest.TestCase):
    def test_gaps_forecast_and_cohorts(self):
        meeting=dict(state='Completed',month='2032-01',client='one',outcome='Confirmed')
        r=dict(coverage='',metrics={},meetings=[meeting,meeting,dict(meeting,client='two',outcome='Rejected')],
               sales=[dict(id='a',date='2032-01-31'),dict(id='b',date='2032-01-31')],
               inventory=[dict(id='c',location='Here',status='Available')],
               demand=[dict(day=f'2032-0{i}-01',location='Here',features='Trees',requests=i) for i in [1,2,3]])
        facts={'a':dict(listed='2032-01-01')}
        def run():return historical(r,{'a':{},'b':{}},[],facts,date(2032,4,2),None,None)
        self.assertEqual(run()['conversion'][0]['percent'],50)
        self.assertEqual(r['metrics']['Mean days to sale'],30)
        self.assertIsNone(r['sales'][1]['daysOnMarket'])
        self.assertEqual(r['supply'][0]['projected'],2)
        self.assertEqual(r['supply'][0]['gap'],'Incomplete coverage')
        facts['c']=dict(reviewed=True,features=[])
        r['demand'].pop()
        self.assertEqual(run()['supply'][0]['gap'],'No verified match')
        self.assertIsNone(r['supply'][0]['projected'])
        facts['c']['features']=['Trees']
        self.assertEqual(run()['supply'][0]['matches'],1)
