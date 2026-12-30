import L from 'leaflet';
import React,{useEffect,useState} from 'react';
import {api,base} from './api';
export default function Dashboard({d,open,select}){
 const [filters,set]=useState<Record<string,string>>({}),[r,load]=useState<any>(),[error,fail]=useState(''),[query,search]=useState('');
 const [revision,reload]=useState(0);
 const [group,view]=useState('inventory'),[match,filter]=useState<any>(null);
 const params=new URLSearchParams(Object.entries(filters).filter(([,v])=>!!v)).toString();
 useEffect(()=>{let live=true;load(null);fail('');filter(null);api('analytics?'+params).then(x=>live&&load(x)).catch(e=>live&&fail(e.message));return()=>{live=false}},[params,d,revision]);
 function update(k,v){set({...filters,[k]:v})}
 function period(k){
 const day=new Date(new Date().toLocaleString('en-US',{timeZone:'Asia/Kolkata'}));
 const date=x=>[x.getFullYear(),String(x.getMonth()+1).padStart(2,'0'),String(x.getDate()).padStart(2,'0')].join('-');
 const a=new Date(day),b=new Date(day),prev=k.startsWith('Previous');
 if(k==='Yesterday'){a.setDate(a.getDate()-1);b.setDate(b.getDate()-1)}
 if(k.startsWith('Last'))a.setDate(a.getDate()-parseInt(k.slice(5))+1);
 if(k.endsWith('week')){a.setDate(a.getDate()-(a.getDay()+6)%7-(prev?7:0));if(prev)b.setTime(a.getTime()+6*86400000)}
 if(k.endsWith('month')||k.endsWith('quarter')){const n=k.endsWith('month')?1:3;a.setDate(1);a.setMonth(Math.floor(a.getMonth()/n)*n);if(prev){b.setTime(a.getTime()-1);a.setMonth(a.getMonth()-n)}}
 if(k==='Current year')a.setMonth(0,1);
 if(k==='Financial year')a.setFullYear(a.getFullYear()-(a.getMonth()<3?1:0),3,1);
 set({...filters,start:date(a),end:date(b)})
 }
 const options={location:d.sites.map(t=>t.name),status:d.sites.map(t=>t.status),stage:d.clients.map(c=>c.stage),outcome:d.meetings.map(m=>m.outcome)};
 const maps={'Meeting day':['meetings','day'],'Meeting week':['meetings','week'],'By client':['meetings','client'],'By property':['meetings','site'],Outcome:['meetings','outcome'],Area:['inventory','areaBand'],'Sales location':['sales','location'],Inventory:['inventory','status'],Location:['inventory','location'],'Client stage':['clients','stage'],Appointments:['meetings','state'],'Meeting month':['meetings','month']};
 const rows=(r?.[group]||[]).filter(row=>(!match||match(row))&&JSON.stringify(row).toLowerCase().includes(query.toLowerCase()));
 function inspect(row){if(group==='inventory'||group==='sales')select(d.sites.find(t=>t.id===row.id));else open(group==='clients'?'Client profile':'Edit meeting',d[group].find(t=>t.id===row.id))}
 return <section className="reports">
 <select aria-label="Date range" value="" onChange={e=>period(e.target.value)}><option value="" disabled>Reporting period</option>{['Today','Yesterday','Last 7 days','Last 30 days','Current week','Previous week','Current month','Previous month','Current quarter','Previous quarter','Current year','Financial year'].map(k=><option key={k}>{k}</option>)}</select>
 {['start','end'].map(k=><label key={k}>{k}<input type="date" value={filters[k]||''} onChange={e=>update(k,e.target.value)}/></label>)}
 {Object.entries(options).map(([k,list])=><label key={k}>{k}<select value={filters[k]||''} onChange={e=>update(k,e.target.value)}><option value="">All</option>{Array.from(new Set<string>(list.filter(Boolean))).map(v=><option key={v}>{v}</option>)}</select></label>)}
 <button onClick={()=>{set({});search('');filter(null);view('inventory')}}>Reset</button>
 {error?<p role="alert">{error}</p>:!r?<div className="reportsLoading" role="status"><span>Calculating metrics…</span><i/><i/><i/></div>:<>
 <h3>{r.summary}</h3><p>{r.coverage}</p>
 {['pdf','xlsx'].map(k=><a key={k} href={base+'/api/analytics?'+params+'&export='+k} download>Download {k.toUpperCase()} </a>)}
 <details><summary>Monthly client conversion</summary>
 {r.conversion.length?r.conversion.map(v=><button key={v.month} onClick={()=>{view('meetings');search('');filter(()=>row=>row.state==='Completed'&&row.month===v.month)}}>{v.month} · {v.confirmed} of {v.clients} <meter max={100} value={v.percent}/> {v.percent}%</button>):<p>No completed appointments in this selection.</p>}</details>
 <details><summary>Demand forecast and inventory gaps</summary>
 <p>Estimate window: {r.forecastMonths.join(', ')}. Counts measure requests, not buyers. Matches use verified features on currently available properties in this selection.</p>
 {r.supply.length?r.supply.map(v=><button className="reportRow" key={v.location+v.feature} onClick={()=>{view('inventory');search('');filter(()=>row=>row.location===v.location&&row.status==='Available')}}>{v.location} · {v.feature} · {v.requests} requests · {v.matches} matches ({v.reviewed}/{v.available} reviewed) · {v.gap} · Next month: {v.projected??'Insufficient data'}</button>):<p>No requests recorded in this selection.</p>}
 </details>
 <ReviewInventory r={r} reload={()=>reload(n=>n+1)}/>
 <Demand report={r} locations={options.location} refresh={()=>reload(n=>n+1)}/>
 <Density r={r} choose={ids=>{view("inventory");search("");filter(()=>row=>ids.includes(row.id))}}/>
 <div className="metrics">{Object.entries(r.metrics).map(([k,v])=><div key={k}>{k}<strong>{String(v??'Unavailable')}</strong></div>)}</div>
 {Object.entries(r.charts).map(([k,counts]:any)=><details key={k}><summary>{k}</summary>
 {Object.keys(counts).length===0?'No dated records':Object.entries(counts).sort().map(([label,n]:any)=><button key={label} onClick={()=>{const [g,field]=maps[k]||['sales','date'];view(g);search('');filter(()=>row=>k==='Sales quarter'?row.date.slice(0,4)+' Q'+Math.ceil(+row.date.slice(5,7)/3)===label:field==='date'||field==='time'?row[field].startsWith(label):(row[field]||'Unrecorded')===label)}}>{label}<meter min="0" max={Math.max(...Object.values<number>(counts))} value={n}/>{n}</button>)}</details>)}
 {['inventory','clients','meetings','sales'].map(k=><button key={k} onClick={()=>{view(k);filter(null);search('')}}>{k} ({r[k].length})</button>)}
 <h3>{group} · {rows.length}</h3><input type="search" placeholder="Search matching records" aria-label="Search matching records" value={query} onChange={e=>search(e.target.value)}/>
 {rows.map((row,i)=><button className="reportRow" key={i} onClick={()=>inspect(row)}>{Object.entries(row).filter(([k])=>!['lat','lon'].includes(k)).map(([k,v])=>k+' '+(v??'—')).join(' · ')}</button>)}</>}
 </section>
}

function Density({r,choose}){
 const ref=React.useRef<HTMLDivElement>(null);
 const [layer,set]=useState('Properties');
 const [visible,display]=useState(true);
 useEffect(()=>{
 const points=r.inventory.filter(t=>Number.isFinite(t.lat)&&Number.isFinite(t.lon));
 if(!points.length||!visible)return;
 const map=L.map(ref.current,{maxZoom:22,attributionControl:false,scrollWheelZoom:false});
 map.fitBounds(points.map(t=>[t.lat,t.lon]),{maxZoom:19});
 const marks=L.layerGroup().addTo(map);
 function draw(){
 marks.clearLayers();
 const bins=new Map();
 for(const t of points){
 const count=layer==='Interest'?t.active:layer==='Available'?Number(t.status==='Available'):layer==='Sales'?r.sales.filter(x=>x.id===t.id).length:layer==='Meetings'?r.meetings.filter(x=>x.site===t.id).length:1;
 if(!count)continue;
 const p=map.project([t.lat,t.lon]);const key=[Math.floor(p.x/36),Math.floor(p.y/36)].join(',');
 const bin=bins.get(key)||{ids:[],count:0,x:0,y:0};bin.ids.push(t.id);bin.count+=count;bin.x+=p.x;bin.y+=p.y;bins.set(key,bin)
 }
 for(const b of bins.values()){
 const pos=map.unproject(L.point(b.x/b.ids.length,b.y/b.ids.length));
 L.circleMarker(pos,{radius:Math.min(26,5+Math.sqrt(b.count)*3),fillOpacity:.65,color:'#007869'}).bindTooltip(String(b.count)).on('click',()=>choose(b.ids)).addTo(marks)
 }
 }
 map.on('zoomend',draw);draw();return()=>{map.remove()}
 },[r,layer,visible]);
 return <><label>Density layer<select value={layer} onChange={e=>set(e.target.value)}>{['Properties','Available','Interest','Sales','Meetings'].map(k=><option key={k}>{k}</option>)}</select></label>
 <label><input type="checkbox" checked={visible} onChange={e=>display(e.target.checked)}/>Show map</label>
 <div ref={ref} hidden={!visible} style={{height:230,background:'#e2efef'}}/>
 <small>Recorded property centres, accuracy unverified. Larger circles indicate higher counts. Select a circle to list properties below. No photo or client coordinates.</small></>
}

function Demand({report:r,locations,refresh}){
 const [saving,busy]=useState(false),[message,notify]=useState('');
 async function submit(e){
  e.preventDefault();
  const form=e.currentTarget,values=new FormData(form);
  if(!values.getAll('tags').length||values.getAll('tags').length>6)return notify('Choose one to six features.');
  busy(true);
  try{await api('analytics/request',{location:values.get('location'),tags:values.getAll('tags')});form.reset();refresh()}
  catch(err){notify(err.message)}finally{busy(false)}
 }
 return <section aria-label="Trends">
 {r.previous?<><h3>Compared with {r.previous}</h3><div className="metrics">{Object.entries(r.comparison).map(([k,v]:any)=><div key={k}>{k}<strong>{v.current} vs {v.previous}</strong>{v.delta>0?'+':''}{v.delta} · {v.growth===null?'No baseline':v.growth+'%'}</div>)}</div></>:<p>Choose both dates to compare with the previous period.</p>}
 <details><summary>Recorded requests and inventory changes</summary>
 {Object.entries({...r.requests,'Inventory changes':r.inventoryChanges}).map(([title,counts]:any)=><div key={title}><h4>{title}</h4>{Object.keys(counts).length?Object.entries(counts).map(([key,v]:any)=><p key={key}>{key} <meter value={v} max={Math.max(...Object.values<number>(counts))}/> {v}</p>):'No recorded activity in this range.'}</div>)}
 <form onSubmit={submit}><h4>Record one request today</h4>
 <p>Only record features explicitly requested. This adds one anonymous count for today, the location and the combination selected. Active filters may hide the new count.</p>
 <select aria-label="Requested location" name="location" required defaultValue=""><option disabled value="">Choose location</option>{Array.from(new Set<string>(locations)).map(v=><option key={v}>{v}</option>)}</select>
 <fieldset><legend>Choose up to six features</legend>{r.features.map(v=><label key={v}><input type="checkbox" name="tags" value={v}/>{v}</label>)}</fieldset>
 <p role="status">{message}</p><button className="primary" type="submit" disabled={saving}>Add anonymous count</button></form></details></section>
}

function ReviewInventory({r,reload}){
 const [id,pick]=useState(''),[error,fail]=useState(''),[saving,busy]=useState(false)
 const previous=r.reviews[id]
 async function submit(e){
  e.preventDefault()
  const form=new FormData(e.currentTarget)
  const features=form.getAll('feature'),reviewed=form.has('reviewed'),listed=form.get('listed')||null
  if(features.length&&!reviewed)return fail('Verify the full feature list before saving.')
  if(!confirm('Replace the review for '+id+'? Listing date: '+(listed||'unknown')+'. Features: '+(reviewed?features.join(', ')||'none':'unverified')))return
  busy(true)
  try{await api('analytics/inventory-review',{id,revision:previous?.revision||0,features,reviewed,listed});reload()}
  catch(err){fail(err.message)}finally{busy(false)}
 }
 return <details><summary>Verify property features and listing date</summary>
 <p>Use documented facts only. Leave the date blank when unknown. A full review means every unchecked feature is confirmed absent.</p>
 <select aria-label="Property to verify" value={id} onChange={e=>{pick(e.target.value);fail('')}}><option value="">Choose property</option>{r.inventory.map(t=><option key={t.id} value={t.id}>{t.id} · {t.location}</option>)}</select>
 {id&&<form key={id} onSubmit={submit}>
 <label>Listing date<input type="date" name="listed" defaultValue={previous?.listed||''}/></label>
 <fieldset><legend>Documented features</legend>{r.features.map(tag=><label key={tag}><input type="checkbox" name="feature" value={tag} defaultChecked={previous?.features.includes(tag)}/>{tag}</label>)}
 <label><input type="checkbox" name="reviewed" defaultChecked={previous?.reviewed}/>I verified the full feature list</label></fieldset>
 <button disabled={saving}>Save review</button><p role="alert">{error}</p></form>}</details>
}
