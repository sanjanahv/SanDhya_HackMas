import numpy as np, onnxruntime as ort, json, functools,threading
from PIL import ImageOps,Image
from tokenizers import Tokenizer
opt=ort.SessionOptions()
opt.intra_op_num_threads=3
def session(name):
 from model_assets import verify_file
 return ort.InferenceSession(verify_file(name+'.onnx'),opt,providers=['CPUExecutionProvider'])
class LazySession:
 def __init__(self,name):self.name=name;self.value=None;self.lock=threading.Lock()
 def run(self,*args,**kwargs):
  with self.lock:
   if self.value is None:self.value=session(self.name)
  return self.value.run(*args,**kwargs)
clip=LazySession('vision_model_quantized')
text=LazySession('text_model_quantized')
det=LazySession('detr')
INDEX_VERSION='clip-vit-b32-five-crops-v1'
with open('models/detr.json',encoding='utf8') as label_file:
 labels=json.load(label_file)['id2label']
tok=Tokenizer.from_file('models/tokenizer.json')
tok.enable_truncation(max_length=77)
def norm(v):return v/np.linalg.norm(v)
@functools.lru_cache(256)
def embed(q):
 ids=tok.encode('a photo of '+q).ids
 return norm(text.run(None,{'input_ids':np.array([ids],dtype=np.int64)})[0][0])
@functools.lru_cache(256)
def scene_query(term):
 # Multiple views of a clue reduce prompt sensitivity. Suppress generic
 # real-estate content shared by most images, preserving the specific clue.
 templates=("{}", "a vacant lot with {} nearby", "{} in the background",
            "{} beside an empty plot of land in India", "a street scene showing {}",
            "a close up of {}")
 signal=norm(np.mean([embed(p.format(term)) for p in templates],axis=0))
 return signal-.35*background()

@functools.lru_cache(1)
def background():
 return norm(np.mean([embed(p) for p in ("an empty plot of land","an outdoor scene in India",
        "a vacant lot","a street scene","a real estate photograph")],axis=0))

def similarity(photos,terms):
 # Every column is one requested clue, applied to the frame and its crops.
 queries=np.stack([scene_query(t) for t in terms]).T
 scores=np.asarray([v for m,v in photos],dtype=np.float32)@queries
 for i,(m,v) in enumerate(photos):
  if m.get("regions"):
   best=(np.asarray(m["regions"],dtype=np.float32)@queries).max(0)
   scores[i]+=.65*np.maximum(0,best-scores[i])
 return scores

def pixels(im,m,s):
 return ((np.asarray(im)/255-m)/s).astype('float32').transpose(2,0,1)[None]
def vector(im):
 x=pixels(ImageOps.fit(im,(224,224),Image.Resampling.BICUBIC),[.48145466,.4578275,.40821073],[.26862954,.26130258,.27577711])
 vec=norm(clip.run(None,{'pixel_values':x})[0][0])
 return vec
from pathlib import Path
attrs=np.load('models/attributes.npz') if Path('models/attributes.npz').exists() else None
road=np.load('models/road.npz') if Path('models/road.npz').exists() else None
def road_score(v):
 return .5 if road is None else float(np.clip(np.asarray(v)@road['w']+road['b'],0,1))
def regions(im):
 w,h=im.size
 return [vector(im.crop((int(w*x),int(h*y),int(w*(x+.65)),int(h*(y+.65))))).round(6).tolist() for x,y in [(0,0),(.35,0),(0,.35),(.35,.35)]]
def index(im):
 vec,tags,_=index_details(im)
 return vec,tags
def index_details(im):
 vec=vector(im)
 y=pixels(im.resize((512,512)),[.485,.456,.406],[.229,.224,.225])
 logits,boxes=det.run(None,{'pixel_values':y,'pixel_mask':np.ones((1,64,64),dtype=np.int64)})
 probs=np.exp(logits[0]-logits[0].max(1,keepdims=True))
 probs/=probs.sum(1,keepdims=True)
 tags=sorted({labels[str(p.argmax())] for p in probs if p.argmax()!=91 and p.max()>.65})
 if attrs is not None:
  tags=sorted(set(tags).union(str(n) for n,score in zip(attrs['names'],vec@attrs['w']+attrs['b']) if score>.69))
 if road_score(vec)>.75:tags.append('road')
 detections=[dict(label=labels[str(p.argmax())],confidence=round(float(p.max()),5),box=[round(float(v),6) for v in box],coordinates='normalized centre-x centre-y width height',source='DETR') for p,box in zip(probs,boxes[0]) if p.argmax()!=91 and p.max()>.65]
 return vec.tolist(),tags,detections
