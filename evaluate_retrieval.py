"""Local retrieval benchmark. Captions establish target IDs but are excluded in visual-only mode."""
import os,sqlite3,tempfile,json
from pathlib import Path
probes={
32:'pink kerbstones beside tall trees',33:'orange rooftops from above',36:'red dirt piled near a white corner house',
42:'slabs of concrete flanked by buildings',45:'tree trunk blocking an unfinished building',
46:'tilted fence posts in red earth',49:'branching tree near a white house',50:'hut in front of palm trees',
54:'distant electricity transmission pylon',55:'rubble outside the pink building',61:'white apartments behind a short block wall',
63:'blue sheets around the construction site',68:'thick bushes with a peach building behind them',
76:'drone view of a junction near palms',81:'white pillar in front of a backlit high rise',
85:'white car parked in the shade of trees',87:'two vertical poles with dry weeds between them',
91:'wooden pole leaning over a drain',94:'scooter parked next to a dirt pile'}
def measure(rank,photos):
 ids={m['id']:m['site'] for m in photos}
 results={}
 for notes in [False,True]:
  ranks={}
  for number,clue in probes.items():
   ranked=rank('show me the plot with '+clue,use_notes=notes,all_scores=True)
   sites=[ids[r['id']] for r in ranked]
   key=f'PHOTO-{number}'
   ranks[key]=sites.index(key)+1 if key in sites else None
  results['hybrid' if notes else 'visual']=dict(ranks=ranks,top={k:sum(v is not None and v<=k for v in ranks.values()) for k in (1,3,8)})
  print('notes',notes,results['hybrid' if notes else 'visual'],flush=True)
 return results
if __name__=='__main__':
 with tempfile.TemporaryDirectory(dir='tmp') as directory:
  os.environ['FLOW_DATA']=directory
  with sqlite3.connect('file:storage/flow.db?mode=ro',uri=True) as src,sqlite3.connect(Path(directory)/'flow.db') as db:src.backup(db)
  db.close();src.close()
  import server
  try:
   result=measure(server.rank_photos,server.get()['photos'])
   Path('tmp/retrieval-report.json').write_text(json.dumps(result,indent=2))
  finally:server.db.close()
