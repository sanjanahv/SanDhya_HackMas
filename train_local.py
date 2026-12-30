"""Bengaluru listing-level cross-validation, road prominence only."""
from pathlib import Path
import vision,json,numpy as np
from PIL import Image
positive=[0,3,17,18,19,21,27,29,32,35,42,46,66,67,76,77,78,79,80,81,89,102,103,106,109,113,114,115,116,117,118,119,122,123,124,125,126,127,128]
negative=[1,22,28,30,31,33,34,36,37,38,39,40,41,44,45,47,59,60,61,65,82,92,95,98,99,101,107,108,110,130,131]
ids=positive+negative
cache=Path('tmp/plots')
info=json.loads((cache/'listings.json').read_text())
group=np.array([info[i]['ref'] for i in ids])
assert not set(group)&{m['ref'] for m in json.load(open('manifest.json'))}
x=np.stack([vision.vector(Image.open(cache/f'{i}.jpg').convert('RGB')) for i in ids])
y=np.array([float(i in positive) for i in ids])
def fit(x,y):
 u=x.mean(0);z=x-u
 w=z.T@np.linalg.solve(z@z.T+.25*np.eye(len(y)),y-y.mean())
 return w,y.mean()-u@w
p=np.zeros_like(y)
for r in set(group):
 test=group==r
 w,b=fit(x[~test],y[~test])
 p[test]=x[test]@w+b
a=(p[y==1,None]>p[y==0]).mean()
print(a,flush=True)
w,b=fit(x,y)
if a>=.72:np.savez('models/road.npz',w=w,b=b)
Path('local-validation.json').write_text(json.dumps(dict(frames=len(x),listings=len(set(group)),heldout_auc=float(a),enabled=bool(a>=.72),task='road as primary subject'),indent=2))
