import os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))

import server,security
from scripts import maintenance

class RobustnessTests(unittest.TestCase):
    def test_health_and_metrics_endpoints(self):
        body=server.health()
        self.assertEqual(body['status'],'ok')
        self.assertEqual(body['mode'],'demo')
        self.assertGreaterEqual(body['uptimeSeconds'],0)
        mbody=server.metrics()
        self.assertGreaterEqual(mbody['requestsTotal'],0)
        self.assertEqual(mbody['errorsTotal'],0)

    def test_rbac_roles_mapping(self):
        mw=security.AccessMiddleware.__new__(security.AccessMiddleware)
        class FakeKey: key='k'
        class FakeKeys:
            def get_signing_key_from_jwt(self,_):return FakeKey()
        mw.keys=FakeKeys()
        def fake_decode(token,*a,**k):
            if token=='viewer':return {'sub':'u1','roles':['viewer']}
            if token=='agent':return {'sub':'u2','roles':['agent']}
            if token=='admin':return {'sub':'u3','role':'admin'}
            return {'sub':'u4'}
        with patch.dict(os.environ,{'FLOW_OIDC_AUDIENCE':'aud','FLOW_OIDC_ISSUER':'https://iss'}),patch('jwt.decode',side_effect=fake_decode):
            self.assertEqual(mw.authenticate('Bearer viewer',False),'u1')
            self.assertIs(mw.authenticate('Bearer viewer',True),False)
            self.assertEqual(mw.authenticate('Bearer agent',True),'u2')
            self.assertEqual(mw.authenticate('Bearer admin',True),'u3')

    def test_backup_and_restore_rehearsal(self):
        with tempfile.TemporaryDirectory() as tmp:
            bdir=Path(tmp)/'backup'
            rdir=Path(tmp)/'restored'
            bres=maintenance.backup(bdir)
            self.assertGreater(bres['backedUpFiles'],0)
            self.assertTrue((bdir/'checksums.json').exists())
            rres=maintenance.restore(bdir,rdir)
            self.assertEqual(rres['restoredFiles'],bres['backedUpFiles'])
