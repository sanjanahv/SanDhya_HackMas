"""Small CPU sentence encoder and trained domain-specific intent head."""
import numpy as np,onnxruntime as ort,json,re,functools
from tokenizers import Tokenizer
from pathlib import Path
base=Path("models/language")
tok=Tokenizer.from_file(str(base/"tokenizer.json"))
tok.enable_truncation(max_length=96)
tok.enable_padding(pad_id=0,pad_token="[PAD]")
opts=ort.SessionOptions()
opts.intra_op_num_threads=2
opts.enable_cpu_mem_arena=False
net=None
import threading
guard=threading.RLock()
def encode(texts):
  global net
  with guard:
   if net is None:
    from model_assets import verify_file
    net=ort.InferenceSession(verify_file('language/model_quantized.onnx'),opts,providers=['CPUExecutionProvider'])
   vectors=[]
   for text in texts:
    data=tok.encode_batch([text])
    x=np.asarray([v.ids for v in data],dtype=np.int64)
    mask=np.asarray([v.attention_mask for v in data],dtype=np.int64)
    h=net.run(None,dict(input_ids=x,attention_mask=mask,token_type_ids=np.zeros_like(mask)))[0]
    vec=(h*mask[:,:,None]).sum(axis=1)
    vectors.append((vec/np.linalg.norm(vec,axis=1,keepdims=True))[0])
   return np.asarray(vectors)
def train():
 from scripts.train_intents import train as offline_train
 offline_train(base,encode)
if __name__=='__main__':train()
else:
 with np.load(base/'intent.npz') as head: weights,names=head['w'],head['names']
 @functools.lru_cache(256)
 def predict(q):
  scores=encode([q])[0]@weights
  return str(names[scores.argmax()]),float(scores.max())
