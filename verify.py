"""Check real records and retrieval on a completely separate, new photo collection."""
import os,uuid,json
from pathlib import Path
os.environ['FLOW_DATA']='tmp/qa-'+uuid.uuid4().hex
from server import *
from shapely.geometry import Polygon,Point
from starlette.datastructures import UploadFile
recs=json.load(open('manifest.json'))
assert len(recs)==len(set(m['ref'] for m in recs))==100
con=sqlite3.connect('storage/flow.db')
data=json.loads(con.execute('select content from state').fetchone()[0])
assert con.execute("select count(*) from photos where meta like '%Zen Park%'").fetchone()[0]==0
for m in recs:
 original=Path('test-data')/m['file']
 stamped=Path('Geotagged')/m['file']
 assert Image.open(stamped).height>Image.open(original).height
 key=hashlib.sha256(original.read_bytes()).hexdigest()
 row=con.execute('select meta,vec from photos where id=?',(key,)).fetchone()
 assert json.loads(row[0]).get('referenceClients')
 assert len(json.loads(row[1]))==512 and len(json.loads(row[0])['regions'])==4
con.close()
src=json.load(open('parcels.json'))
assert len(data['sites'])==len(src)==96
for s,t in zip(src,data['sites']):
 assert s['polygon']==t['polygon']
 g=Polygon(t['polygon'])
 assert g.is_valid and g.contains(Point(t['lat'],t['lon']))
 assert not match(dict(lat=t['lat'],lon=t['lon'],accuracy=22))
 if abs(t['area']/float(t['record'])-1)>.1:assert not match(dict(lat=t['lat'],lon=t['lon'],accuracy=1))
assert not rows()
print('Verified gallery, source geometry, 96 pin interiors and location gates',flush=True)
# Only previously unseen photos, excluded from both training runs and from demo.
files=[43,88,90,97]
# Use untouched photos only. No training scene in this set.
import ast; tree=ast.parse(Path('train_local.py').read_text()); training_ids=[i for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.value,ast.List) for i in ast.literal_eval(n.value)]; assert not set(files).intersection(training_ids)
for i in files:
 f=Path(f'tmp/plots/{i}.jpg')
 if not f.exists():continue
 raw=f.read_bytes()
 m=check(UploadFile(io.BytesIO(raw),filename='unknown.jpg'),'{}')
 m.update(client='0',site='pending',notes='',address='Bengaluru')
 k=add(UploadFile(io.BytesIO(raw),filename='unknown.jpg'),json.dumps(m))
 tasks[k].result()
 assert job(k)=='indexed'
 assert check(UploadFile(io.BytesIO(raw),filename='other.jpg'),'{}')['duplicate']
 print('Uploaded',i,m['id'][:7],flush=True)
for q in ['a paper site plan with a green highlighted section','a brick red house and an empty plot','a gravel road under construction','tall palm trees','a tree and a compound wall']:
 out=search(q)
 assert out
 print(q,[(r['id'][:7],r['score']) for r in out[:3]],flush=True)
assert search('a paper site plan with a green highlighted section')[0]['id']==hashlib.sha256(Path('tmp/plots/90.jpg').read_bytes()).hexdigest()
assert len(search('Aditi Rao'))==len(files)
print('PASS unseen images, identical names, no site or location supplied, client filter')
