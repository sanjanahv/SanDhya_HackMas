import React,{useState} from 'react';
import {api,media} from './api';
export function BulkPhotos({photos,sites,refresh,onError}){
 const [ids,pick]=useState<string[]>([]),[site,choose]=useState(''),[preview,review]=useState<any>(),[busy,wait]=useState(false),[ack,acknowledge]=useState(false);
 const rows=photos.filter(p=>ids.includes(p.id));
 async function run(confirm=false){wait(true);try{const result=await api('clients/photo-assignment',{site,photos:Object.fromEntries(rows.map(p=>[p.id,p.geo?.revision||0])),confirm,ack});if(result.saved){review(null);pick([]);await refresh()}else{review(result);acknowledge(false)}}catch(e){review(null);onError(e.message)}finally{wait(false)}}
 return <details><summary>Assign multiple photos to a property</summary><p>Add a confirmed property link to up to 50 photos. Original files, coordinates and prior links are preserved. Use location history to undo an individual association.</p>
 <label>Property<select value={site} disabled={busy} onChange={e=>{choose(e.target.value);review(null)}}><option value="">Choose property</option>{sites.map(s=><option key={s.id} value={s.id}>{s.id} · {s.name}</option>)}</select></label>
 <div style={{maxHeight:260,overflow:'auto'}}>{photos.map(p=><label key={p.id} style={{display:'flex',alignItems:'center',gap:8}}><input type="checkbox" style={{width:'auto'}} disabled={busy||(!ids.includes(p.id)&&ids.length>=50)} checked={ids.includes(p.id)} onChange={e=>{pick(e.target.checked?[...ids,p.id]:ids.filter(i=>i!==p.id));review(null)}}/><img width="50" alt="" src={media(p)}/>{p.site||'Unassigned'} · {p.id.slice(0,10)}</label>)}</div>
 <button disabled={busy||!site||!ids.length} onClick={()=>run()}>Preview {ids.length} assignments</button>
 {preview&&<div><h4>Confirm {ids.length} photos linked to {site}</h4>{preview.previews.map(p=><p key={p.id}>{p.id.slice(0,10)} · {p.warnings.join(' · ')||'No spatial warnings'}</p>)}<label><input style={{width:'auto'}} type="checkbox" checked={ack} onChange={e=>acknowledge(e.target.checked)}/>I reviewed these photos, the destination and all warnings</label><button disabled={busy||!ack} onClick={()=>run(true)}>Confirm assignments</button><button onClick={()=>review(null)}>Cancel</button></div>}</details>
}
