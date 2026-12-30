"""End-to-end disposable upload/review tests. Visual inference alone is stubbed."""
import hashlib
import io
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from PIL.TiffImagePlugin import IFDRational as R
from fastapi.testclient import TestClient

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
(root/'tmp').mkdir(exist_ok=True)
folder=Path(tempfile.mkdtemp(dir=root/'tmp'))
os.environ.update(FLOW_DATA=str(folder),FLOW_MODE='demo',FLOW_TEST_MEMORY='0',PYTHON_DOTENV_DISABLED='1',
                  FLOW_CLOUD_DAILY_CALLS='0',FLOW_REVIEWED_EVIDENCE='',OPENAI_API_KEY='')
import store
import server
from geo_core import distance
from pillow_heif import register_heif_opener
register_heif_opener()


def image(n,fmt='JPEG',gps=True,bad=False):
    e=Image.Exif()
    if gps:
        e[34853]={1:'X' if bad else 'S',2:(R(32),R(3),R(0)),3:'W',4:(R(50),R(5),R(0)),31:R(7)}
        e[34665]={36867:'2022:02:02 02:02:02',36881:'-03:00'}
    raw=io.BytesIO()
    Image.new('RGB',(75+n,60),(n,20,40)).save(raw,format=fmt,exif=e)
    return raw.getvalue()


def run(c):
    def upload(path,raw,info):
        return c.post('/api/'+path,files={'file':('upload',raw)},data={'info':json.dumps(info)})
    assert upload('check',b'invalid',{}).status_code==400
    initial=store.state()
    sites=initial['sites']
    ref=next(s for s in sites if s.get('client'))
    device=dict(lat=ref['lat'],lon=ref['lon'],accuracy=75)
    assert device['lat']>0
    snap=store.db.execute('SELECT content FROM state').fetchone()[0]
    keys=[]
    for i,fmt in enumerate(('JPEG','PNG','JPEG','JPEG','HEIF')):
        raw=image(i,fmt,i!=1,i==2)
        info={'device':device} if i==3 else {}
        r=upload('check',raw,info)
        assert r.status_code==200,(fmt,r.status_code)
        data=r.json()
        assert not data['site']
        if i in (0,3,4):
            assert data['lat']==-32.05 and abs(data['lon']+50+5/60)<1e-7
            assert 'Outside the project region' in data['evidence']['issues']
        if i==1:assert not data['evidence']['capture']
        if i==2:assert 'Malformed GPS metadata' in data['evidence']['issues']
        if i==3:assert 'EXIF and device coordinates disagree' in data['evidence']['issues']
        info.update(id=data['id'],site='pending',client=ref['client'])
        if data['evidence']['issues']:assert upload('add',raw,info).status_code==422
        info.update(ack=True)
        res=upload('add',raw,info)
        assert res.status_code==200
        k=res.json()
        for _ in range(100):
            if server.job(k)!='pending':break
            time.sleep(.05)
        assert server.job(k)=='indexed'
        assert (folder/data['id']).read_bytes()==raw
        assert c.get('/api/geo/footer/'+data['id']).status_code==200
        keys.append(data['id'])
    for k in keys[:2]:
        body=dict(kind='photo',id=k,action='link',revision=0,site=ref['id'],status='confirmed')
        assert c.post('/api/geo/review',json=body).json()['proposed']['revision']==1
        assert c.post('/api/geo/review',json=dict(body,site='')).status_code==422
        assert c.post('/api/geo/review',json=dict(body,confirm=True,ack=True)).status_code==200
        assert c.post('/api/geo/review',json=body).status_code==409
        ans=server.ask(dict(q='Which client is interested in it?',context={'photo':k}))
        assert ref['client'] in ans['clients']
    assert server.ask(dict(q='Which client is interested in it?',context={'photo':keys[-1]}))['kind']=='clarify'
    body=dict(kind='site',id=ref['id'],action='pin',lat=ref['lat']+.00012,lon=ref['lon'],revision=0)
    def getsite():return next(t for t in server.get()['sites'] if t['id']==ref['id'])
    old=getsite()['geo']['pin']
    assert c.post('/api/geo/review',json=body).status_code==200
    assert getsite()['geo']['pin']==old
    assert c.post('/api/geo/review',json=dict(body,ack=True,confirm=True)).status_code==200
    new=getsite()['geo']['pin']
    assert distance(old,new)>10 and not new['verified']
    assert not c.post('/api/geo/search',json=dict(verified=True)).json()['results']
    test=folder/'test-review.json'
    rec=dict(kind='site',id=ref['id'],revision=1,role='pin',reference='Test evidence',authority='Fixture',
             method='Synthetic',verifiedAt='2000-04-01T12:00:00Z',lat=new['lat'],lon=new['lon'])
    test.write_text(json.dumps([rec]))
    with patch.dict(os.environ,FLOW_REVIEWED_EVIDENCE=str(test)):
        assert getsite()['geo']['pin']['verified']
        assert len(c.post('/api/geo/search',json=dict(verified=True)).json()['results'])==1
        assert c.post('/api/geo/review',json=dict(body,revision=1,action='restore',target=0,confirm=True,ack=True)).status_code==200
        assert getsite()['geo']['pin']==old
    assert c.post('/api/geo/lookup',json={'text':'unknown_'+keys[-1]}).json()==[]
    assert store.db.execute('SELECT content FROM state').fetchone()[0]==snap
    assert all(hashlib.sha256((folder/k).read_bytes()).hexdigest()==k for k in keys)
    assert store.db.execute('PRAGMA integrity_check').fetchone()==('ok',)
    print('PASS five uploads incl JPEG PNG HEIF, warnings, conflict, stale, links, client chain, restore, evidence, hashes and CRM')


if __name__=='__main__':
    with patch('photo_features.extract',return_value=([0.]*512,{})),TestClient(
            server.app,base_url='http://127.0.0.1',client=('127.0.0.1',50000)) as client:
        run(client)
