import unittest,datetime
from business_metrics import report

class Metrics(unittest.TestCase):
 def test_coverage(self):
    t=dict(id='a',name='Area',status='Sold',interests={'c':'Confirmed'})
    u=dict(t,id='b',soldAt='2030-01-01T00:00')
    s=dict(sites=[t,u],clients=[dict(id='c',stage='Confirmed')],photos=[],meetings=[dict(id='m',site='a',client='c',time='2000-01-01T09:00')])
    r=report(s,[('sites','b',{},u,'')])
    self.assertEqual(len(r['sales']),1)
    self.assertEqual(len(r['clients']),1)
    self.assertEqual(r['metrics']['Meeting completion %'],0)
    self.assertEqual(report(s,[],end=datetime.date(2029,12,31))['sales'],[])
    self.assertIsNone(report(s,[],status='Available')['metrics']['Client conversion %'])

