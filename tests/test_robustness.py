import sys,tempfile
from pathlib import Path
from fastapi.testclient import TestClient

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))

import server,security
from scripts import maintenance

def test_health_and_metrics_endpoints():
    body=server.health()
    assert body['status']=='ok' and body['mode']=='demo' and body['uptimeSeconds']>=0
    mbody=server.metrics()
    assert mbody['requestsTotal']>=0 and mbody['errorsTotal']==0

def test_rbac_roles_mapping(monkeypatch):
    mw=security.AccessMiddleware.__new__(security.AccessMiddleware)
    class FakeKey: key='k'
    class FakeKeys:
        def get_signing_key_from_jwt(self,_):return FakeKey()
    mw.keys=FakeKeys()
    import jwt
    def fake_decode(token,*a,**k):
        if token=='viewer':return {'sub':'u1','roles':['viewer']}
        if token=='agent':return {'sub':'u2','roles':['agent']}
        if token=='admin':return {'sub':'u3','role':'admin'}
        return {'sub':'u4'}
    monkeypatch.setenv('FLOW_OIDC_AUDIENCE','aud')
    monkeypatch.setenv('FLOW_OIDC_ISSUER','https://iss')
    monkeypatch.setattr(jwt,'decode',fake_decode)
    assert mw.authenticate('Bearer viewer',False)=='u1'
    assert mw.authenticate('Bearer viewer',True) is False
    assert mw.authenticate('Bearer agent',True)=='u2'
    assert mw.authenticate('Bearer admin',True)=='u3'

def test_backup_and_restore_rehearsal():
    with tempfile.TemporaryDirectory() as tmp:
        bdir=Path(tmp)/'backup'
        rdir=Path(tmp)/'restored'
        bres=maintenance.backup(bdir)
        assert bres['backedUpFiles']>0 and (bdir/'checksums.json').exists()
        rres=maintenance.restore(bdir,rdir)
        assert rres['restoredFiles']==bres['backedUpFiles']
