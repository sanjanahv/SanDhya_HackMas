"""Phase 6 scheduling checks with a fixed clock and synthetic records."""
import datetime as dt,unittest,copy
import app_clock,calendar_service as service

class CalendarRules(unittest.TestCase):
 def setUp(self):
  self.token=app_clock.override.set(dt.datetime(2032,12,30,8,tzinfo=app_clock.IST))
  self.addCleanup(app_clock.override.reset,self.token)
  self.event=dict(id='one',time='2032-12-30T10:00',end='2032-12-30T11:00',title='Fixture')
 def test_overlap_boundaries_and_buffers(self):
  parse=dt.datetime.fromisoformat
  self.assertEqual(service.conflicts([self.event],parse('2032-12-30T10:30'),parse('2032-12-30T11:30')),['one'])
  self.assertEqual(service.conflicts([self.event],parse('2032-12-30T11:00'),parse('2032-12-30T12:00')),[])
  self.assertEqual(service.conflicts([self.event],parse('2032-12-30T11:00'),parse('2032-12-30T12:00'),buffer=15),['one'])
 def test_slots_respect_duration_breaks_and_workdays(self):
  result=service.availability([self.event],'2032-12-30',45,9,17,15,'12:00','13:00',list(range(7)))
  for slot in result['slots']:
   start,end=map(dt.datetime.fromisoformat,(slot['time'],slot['end']))
   self.assertEqual(end-start,dt.timedelta(minutes=45))
   self.assertFalse(service.conflicts([self.event],start,end,buffer=15))
   self.assertFalse(start<dt.datetime(2032,12,30,13) and end>dt.datetime(2032,12,30,12))
  self.assertEqual(service.availability([],'2032-12-30',60,weekdays=[])['slots'],[])
 def test_all_day_and_timezone(self):
  event=dict(id='all',time='2032-12-30T00:00',end='2032-12-31T00:00',allDay=True)
  self.assertEqual(service.availability([event],'2032-12-30')['slots'],[])
  converted=service.interval(dict(time='2032-12-30T04:30:00Z',end='2032-12-30T05:30:00Z'))
  self.assertEqual(converted[0],dt.datetime(2032,12,30,10))
 def test_empty_briefing_and_recorded_notes_only(self):
  state=dict(clients=[],sites=[],meetings=[])
  self.assertEqual(service.calendar_insights(state)['entries'],[])
  state['meetings']=[dict(self.event,client='',site='',notes='Actual fixture notes')]
  result=service.calendar_insights(state)
  self.assertEqual(result['entries'][0]['summary'],'Actual fixture notes')
  self.assertFalse(result['entries'][0]['completed'])
 def test_rejects_invalid_duration(self):
  with self.assertRaises(ValueError):service.availability([],'2032-12-30',-5)
