import unittest
import json
from unittest.mock import patch
from test_hardening import server
import client_management as crm

class ClientWorkspace(unittest.TestCase):
 def test_batch_rollback_and_preview(self):
  import sqlite3
  from test_geo_core import parcel,sample
  db=sqlite3.connect(':memory:');db.execute('CREATE TABLE photos(id TEXT,meta TEXT)')
  db.executemany('INSERT INTO photos VALUES(?,?)',[(k,json.dumps(dict(sample(),id=k))) for k in ('a','b')]);db.commit()
  with patch.object(crm.store,'db',db),patch.object(crm.store,'state',return_value={'sites':[parcel()]}):
   preview=crm.batch_link(crm.BatchLink(site='test',photos={'a':0,'b':0}))
   self.assertFalse(preview['saved'])
   with self.assertRaises(server.HTTPException):crm.batch_link(crm.BatchLink(site='test',photos={'a':0,'b':9},confirm=True,ack=True))
   self.assertEqual(db.execute('SELECT count(*) FROM photos').fetchone()[0],2)
   self.assertTrue(crm.batch_link(crm.BatchLink(site='test',photos={'a':0,'b':0},confirm=True,ack=True))['saved'])
   self.assertEqual(db.execute('SELECT count(*) FROM geo_history').fetchone()[0],2)
  db.close()
 def test_duplicate_matching_and_empty_contacts(self):
  clients=[dict(id='one',name='Same Name',phone='',email=''),dict(id='two',name='Someone',phone='+91 1234567890',email='Person@example.com')]
  self.assertEqual(crm.duplicates(dict(id='one',name='Different'),clients),[])
  self.assertEqual(crm.duplicates(dict(id='three',email=' person@EXAMPLE.com ',phone='911234567890'),clients)[0]['reasons'],['Same email','Same phone'])
 def test_preferences_are_versioned_and_do_not_modify_crm(self):
  state=server.state();id=state['clients'][0]['id']
  with server.db:server.db.execute('DELETE FROM client_preferences WHERE id=?',(id,))
  try:
   before=server.state()
   crm.save_preferences(id,crm.Preferences(budget=100.0))
   with self.assertRaises(server.HTTPException) as err:crm.save_preferences(id,crm.Preferences())
   self.assertEqual(err.exception.status_code,409)
   r=crm.workspace(id)
   for suggestion in r['recommendations']:
    self.assertIn('Budget cannot be checked without verified price',suggestion['unknown'])
   self.assertEqual(server.state(),before)
   with self.assertRaises(server.HTTPException):crm.save_preferences(id,crm.Preferences(revision=1,minArea=500.0,maxArea=100.0))
  finally:
   with server.db:
    server.db.execute('DELETE FROM client_preferences WHERE id=?',(id,))
    server.db.execute('DELETE FROM client_preference_history WHERE id=?',(id,))
