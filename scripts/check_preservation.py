from pathlib import Path
import json,hashlib,sys
root=Path(__file__).resolve().parents[1]
baseline=Path(sys.argv[1])
before=json.loads(baseline.read_text())
changed=[]
for name,digest in before.items():
    p=root/Path(name)
    if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=digest:changed.append(name)
print(json.dumps({'checked':len(before),'changedOrMissing':changed},indent=2))
raise SystemExit(bool(changed))
