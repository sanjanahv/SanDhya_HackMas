"""Fit an acceptance threshold on supplied labels; never fabricates labels."""
import argparse,json,hashlib
from pathlib import Path

def calibrate(rows,max_false_acceptance):
    if len(rows)<40 or sum(bool(r['relevant']) for r in rows)<20 or sum(not r['relevant'] for r in rows)<20:
        raise ValueError('At least 20 independently labeled positives and 20 negatives are required')
    candidates=sorted({float(r['score']) for r in rows})
    negatives=sum(not r['relevant'] for r in rows)
    accepted=[]
    for threshold in candidates:
        fp=sum(not r['relevant'] and r['score']>=threshold for r in rows)/negatives
        recall=sum(r['relevant'] and r['score']>=threshold for r in rows)/sum(bool(r['relevant']) for r in rows)
        if fp<=max_false_acceptance:accepted.append((recall,threshold,fp))
    if not accepted:raise ValueError('No threshold satisfies the false-acceptance target')
    recall,threshold,fp=max(accepted)
    return dict(threshold=threshold,validationRecall=recall,validationFalseAcceptance=fp,samples=len(rows))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('labels',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--index-version',required=True);p.add_argument('--max-false-acceptance',type=float,default=.05);args=p.parse_args()
    data=json.loads(args.labels.read_text())
    if data.get('split')!='validation' or not data.get('provenance'):raise ValueError('Require validation split and real annotation provenance')
    result=calibrate(data['rows'],args.max_false_acceptance)
    result.update(indexVersion=args.index_version,labelHash=hashlib.sha256(args.labels.read_bytes()).hexdigest(),status='validation only; independent final test still required',provenance=data['provenance'])
    args.output.write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
