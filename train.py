"""Learn multi-label scene attributes on frozen CLIP features, grouped by drive."""
import vision, numpy as np,json,time
from pathlib import Path
from PIL import Image, ImageOps
base=Path('tmp/plots/camvid')
for i in range(300):
 if (base/'labels').exists() and len(list((base/'labels').glob('*.png')))>=701 and len(list((base/'images').glob('*.png')))>=701:break
 time.sleep(2)
labels=(base/'codes.txt').read_text().split()
print(labels,flush=True)
files=sorted((base/'images').glob('*.png'))
features=['building','car','fence','pedestrian','pole','tree','wall','sign','bicycle']
kinds=[['Building'],['Car','SUVPickupTruck','Truck_Bus'],['Fence'],['Pedestrian'],['Column_Pole'],['Tree'],['Wall'],['SignSymbol'],['Bicyclist']]
targets=[.12,.025,.015,.003,.003,.10,.025,.004,.002]
X=[];Y=[];groups=[]
for i,p in enumerate(files):
 mask=np.asarray(Image.open(base/'labels'/(p.stem+'_P.png')))
 hist=np.bincount(mask.flatten(),minlength=len(labels))/mask.size
 Y.append([sum(hist[labels.index(k)] for k in names if k in labels)>thr for names,thr in zip(kinds,targets)])
 groups.append(p.stem.split('_')[0][:4])
 img=Image.open(p).convert('RGB')
 X.append(vision.vector(img))
 if i%50==0:print(i,groups[-1],flush=True)
X=np.array(X); Y=np.array(Y,dtype=float);groups=np.array(groups)
np.savez('tmp/plots/features.npz',X=X,Y=Y,groups=groups)
def fit(x,y):
 mean=x.mean(0);z=x-mean
 w=np.linalg.solve(z.T@z+.25*np.eye(z.shape[1]),z.T@(y-y.mean(0)))
 return w,y.mean(0)-mean@w
pred=np.zeros_like(Y)
for g in np.unique(groups):
 test=groups==g
 w,b=fit(X[~test],Y[~test])
 pred[test]=X[test]@w+b
report={}
for j,f in enumerate(features):
 pos=Y[:,j]>0
 if pos.sum()<25 or (~pos).sum()<25:continue
 vals=pred[:,j]
 auc=float((vals[pos,None]>vals[~pos]).mean())
 report[f]=dict(positive=int(pos.sum()),auc=round(auc,3))
print(report,flush=True)
use=np.array([f in report and report[f]['auc']>=.72 for f in features])
w,b=fit(X,Y[:,use])
np.savez('models/attributes.npz',w=w,b=b,names=np.array(features)[use])
Path('training.json').write_text(json.dumps(dict(frames=len(files),groups=np.unique(groups).tolist(),out_of_group=report,enabled=np.array(features)[use].tolist()),indent=2))
