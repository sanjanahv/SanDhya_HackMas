import React,{useEffect,useState} from 'react';
import {api} from './api';
export function ClientWorkspace({id,revision,open,sites,clients}){
 const [data,load]=useState<any>(),[form,set]=useState<any>(),[error,fail]=useState(''),[busy,wait]=useState(false);
 async function refresh(){try{const r=await api('clients/'+encodeURIComponent(id)+'/workspace');load(r);set(r.preferences);fail('')}catch(e){fail(e.message)}}
 useEffect(()=>{load(null);void refresh()},[id,revision]);
 async function save(e){e.preventDefault();wait(true);try{await api('clients/'+encodeURIComponent(id)+'/preferences',form);await refresh()}catch(e){fail(e.message)}finally{wait(false)}}
 return <section aria-label="Client workspace"><h3>Preferences and recommendations</h3>
 {error&&<p role="alert">{error}<button onClick={refresh}>Reload</button></p>}
 {!data?<p role="status">Loading client workspace…</p>:<>
 {!!data.duplicates.length&&<details><summary>Possible duplicate contacts ({data.duplicates.length})</summary><p>Review these records. Shared names and contact details do not prove they are the same person.</p>{data.duplicates.map(c=><button key={c.id} onClick={()=>open('Client profile',clients.find(x=>x.id===c.id))}>{c.name} · {c.reasons.join(', ')}</button>)}</details>}
 <details><summary>Edit recorded preferences</summary><form onSubmit={save}>
 {['locations','features'].map(k=><fieldset key={k}><legend>Preferred {k}</legend>{data[k].map(value=><label key={value} style={{display:'flex',gap:8}}><input style={{width:'auto'}} type="checkbox" checked={form[k].includes(value)} onChange={e=>set({...form,[k]:e.target.checked?[...form[k],value]:form[k].filter(v=>v!==value)})}/>{value}</label>)}</fieldset>)}
 {[['minArea','Minimum area (sq ft)'],['maxArea','Maximum area (sq ft)'],['budget','Budget (INR)']].map(([k,label])=><label key={k}>{label}<input type="number" min="0" step="any" value={form[k]??''} onChange={e=>set({...form,[k]:e.target.value===''?null:+e.target.value})}/></label>)}
 <p>Record only preferences the client has provided. Price checks remain unavailable where verified prices are missing.</p><button disabled={busy}>Save preferences</button></form></details>
 <h4>Available property suggestions</h4>{data.recommendations.length?data.recommendations.map(r=><button className="reportRow" key={r.id} onClick={()=>open('Property details',sites.find(s=>s.id===r.id))}>{r.id} · {r.reasons.join(', ')}{r.unknown.length?' · Needs review: '+r.unknown.join(', '):' · Meets recorded filters'}</button>):<p>No matching suggestions. Add preferences or review available inventory.</p>}
 <details><summary>Recorded activity timeline</summary><p>Includes recorded property relationships, meetings and preference changes. Older interactions without records are unavailable.</p>{data.history.map((h,i)=><p key={i}>{h.at.replace('T',' ')} · {h.action} · {h.record}</p>)}</details>
 </>}
 </section>
}
