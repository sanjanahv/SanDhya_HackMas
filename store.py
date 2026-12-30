import tempfile
from contextvars import ContextVar
import sqlite3,json,hashlib,datetime as dt,io,os,threading
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw,ImageFont
root=Path(os.getenv('FLOW_DATA','storage'))
root.mkdir(parents=True,exist_ok=True)
database=':memory:' if os.getenv('FLOW_TEST_MEMORY')=='1' and os.getenv('FLOW_MODE','demo')=='demo' else root/'flow.db'
db=sqlite3.connect(database,check_same_thread=False)
lock=threading.RLock()
def seed():
 from demo_seed import names_for
 names=names_for('initial')
 notes=['Prefers an east-facing corner plot.','Check road access before the next visit.','Send a copy of the site plan.','Interested in a quiet residential street.','Confirm boundary dimensions.','Review the handover checklist.','Needs space for two cars.','Requested a weekend walkthrough.']
 clients=[dict(id=str(i),name=n,phone='+91 00000 0100'+str(i),email=n.split()[0].lower()+'@example.com',notes=notes[i]) for i,n in enumerate(names)]
 sites=json.loads(Path('parcels.json').read_text())
 for i in range(8):sites[i].update(status='Sold' if i in [1,3,5] else 'Reserved',client=str(i))
 meetings=[]
 for i,days in enumerate([-1,-2,-3,-4,-6,-7,-8,-11,0,0,0,1,2,4,7,9,12,16]):
  d=dt.date.today()+dt.timedelta(days=days)
  meetings.append(dict(id=str(i),client=str(i%8),site=sites[i%8]['id'],title=['Site visit','Document review','Follow-up call'][i%3],time=str(d)+'T'+['10:30','13:00','16:30'][i%3],notes=notes[i%8] if i<8 else ''))
 return dict(clients=clients,sites=sites,meetings=meetings)
db.execute('create table if not exists state(id integer primary key,content text)')
db.execute('create table if not exists photos(id text primary key,meta text,vec text)')
fresh=db.execute('select 1 from state').fetchone() is None
if fresh:
 if os.getenv('FLOW_MODE','demo')=='production':
  initial=dict(clients=[],sites=[],meetings=[],calendarChanges=[],crmVersion=1)
 else:
  initial=seed()
  from relationships import migrate_links
  migrate_links(initial)
 db.execute('insert into state values(1,?)',(json.dumps(initial),))
db.commit()
import ledger
ledger.install(db)
def state():
 with lock:
  s=json.loads(db.execute('select content from state').fetchone()[0])
  s.setdefault('calendarChanges',[])
  for site in s['sites']:
   if 'interests' not in site:
    site['interests']={site['client']:('Confirmed' if site['status']=='Sold' else 'Continue meeting')} if site.get('client') else {}
  return s
def save(s):
 with lock,db:
  prior=state()
  for group in ('clients','sites','meetings'):
   before={r['id']:r for r in prior[group]}
   for row in s[group]:
    old=before.get(row['id'])
    comparable=lambda r:{k:v for k,v in r.items() if k!='revision'}
    if old and comparable(old)!=comparable(row):row['revision']=old.get('revision',0)+1
  db.execute('update state set content=?',(json.dumps(s),))
def cached_features():
 if root.resolve()!=(Path(__file__).resolve().parent/'storage').resolve():return {}
 try:
  cache=json.loads(Path('visual-index/features.json').read_text(encoding='utf8'))
  from photo_features import VERSION
  return {k:v for k,v in cache.items() if isinstance(v,dict) and v.get('version')==VERSION}
 except (OSError,ValueError,AttributeError):return {}

_enrichment=cached_features()
def with_features(meta):
 if meta.get('id') in _enrichment and 'features' not in meta:
  meta['features']=_enrichment[meta['id']]
 return meta

def rows():
 import geo_store
 with lock:
  data=[(with_features(json.loads(m)),json.loads(v)) for m,v in db.execute('select meta,vec from photos order by rowid desc')]
  geo_store.project_photos(db,[p for p,v in data],{s['id'] for s in state()['sites']})
  return data
def migrate():
 s=state()
 if not any(t['id'].startswith('NB-') for t in s['sites']):return
 fresh=seed()['sites']
 remap={}
 for old,new in zip(s['sites'],fresh):
  remap[old['id']]=new['id']
  new.update(status=old['status'],client=old['client'])
 for e in s['meetings']:e['site']=remap.get(e['site'],e['site'])
 s['sites']=fresh
 save(s)
from relationships import migrate_links,ensure_link,demo_photos
# Existing databases are never populated with demo records at import time.
def inside(p,x,y):
 c=False
 for (a,b),(d,e) in zip(p,p[1:]+p[:1]):
  if (b>y)!=(e>y) and x<(d-a)*(y-b)/(e-b)+a:c=not c
 return c
def inspect(raw):
 from pillow_heif import register_heif_opener
 from geo_core import extract
 register_heif_opener()
 with Image.open(io.BytesIO(raw)) as im:
  if im.format not in ('JPEG','PNG','HEIF','WEBP','TIFF','BMP','AVIF','GIF'):raise ValueError('Unsupported image')
  if im.width*im.height>50000000:raise ValueError('Image exceeds 50 megapixels')
  im.load()
  key=hashlib.sha256(raw).hexdigest()
  evidence=extract(im,key)
  gps=evidence['capture'] or {}
  return dict(id=key,evidence=evidence,lat=gps.get('lat'),lon=gps.get('lon'),date=evidence['capturedAt'],accuracy=gps.get('accuracyM'))
def stamp(im,m):
 if m.get('ref'):
  from listing_footer import compose
  return compose(im,m)

 w,h=im.size
 bar=ImageDraw.Draw(im,'RGBA')
 bar.rectangle((0,h-w*.115,w,h),fill=(9,24,34,223))
 def font(size):
  for f in ('C:/Windows/Fonts/segoeuib.ttf','DejaVuSans.ttf'):
   try:return ImageFont.truetype(f,int(size*w))
   except OSError:pass
  return ImageFont.load_default()
 bar.text((w*.025,h-w*.099),m['address'][:43],font=font(.024),fill='white')
 bar.text((w*.835,h-w*.098),'FlowFiles',font=font(.028),fill='#64edd0')
 coords="No GPS" if m.get("lat") is None else f"{m['lat']:.6f}, {m['lon']:.6f}"
 bar.text((w*.025,h-w*.053),coords+"   |   "+(m.get('date') or 'Capture time unknown')+'   |   '+m['origin'],font=font(.018),fill='white')
 return im
report_step=ContextVar('photo_step', default=lambda _:None)
def process(raw,m):
 from photo_features import extract
 id=m['id']
 with lock:
  if db.execute('select 1 from photos where id=?',(id,)).fetchone():return False
 im=ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert('RGB')
 im.thumbnail((2000,2000))
 vec,features=extract(im, report_step.get())
 m.update(features)
 report_step.get()('Saving index')
 m['locationProvenance']=m.get('origin','Unverified')
 original=root/id
 # Publish only complete files. A crash during the write must not poison a retry.
 if not original.exists():
  with tempfile.NamedTemporaryFile(dir=root,suffix='.part',delete=False) as output:
   output.write(raw)
  try:
   os.link(output.name,original)
  except FileExistsError:
   if original.read_bytes()!=raw:raise ValueError('Original checksum conflict')
  finally:Path(output.name).unlink(missing_ok=True)
 elif original.read_bytes()!=raw:raise ValueError('Original checksum conflict')
 if m.get('evidence') and not m.get('ref'):
  from geo_footer import render
  from geo_store import photo
  render(im.copy(),dict(m,geo=photo(m,set()))).save(root/(id+'.jpg'),quality=92)
 else:stamp(im.copy(),m).save(root/(id+'.jpg'),quality=92)
 im.thumbnail((550,420))
 im.save(root/(id+'-sm.jpg'),quality=86)
 with lock,db:
  s=state()
  site=next((t for t in s['sites'] if t['id']==m['site']),None)
  if site and m.get('client') and not site['client'] and site['status']!='Sold':
   site.update(client=m['client'],status='Reserved')
  if site:ensure_link(site,m.get('client'))
  db.execute('insert into photos values(?,?,?)',(id,json.dumps(m),json.dumps(vec)))
  db.execute('update state set content=?',(json.dumps(s),))
 return True
if __name__=='__main__':
 dest=Path('Geotagged');dest.mkdir(exist_ok=True)
 for r in json.load(open('manifest.json')):
  raw=(Path('test-data')/r['file']).read_bytes()
  m=inspect(raw)
  m.update(r)
  process(raw,m)
  if not (dest/r['file']).exists():(dest/r['file']).write_bytes((root/(m['id']+'.jpg')).read_bytes())
  print(m['file'],flush=True)

 with db:demo_photos(db,state())
