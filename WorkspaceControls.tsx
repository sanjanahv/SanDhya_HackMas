import React,{useEffect,useRef,useState} from 'react';
import {SlidersHorizontal} from 'lucide-react';
import {media} from './api';
import {PhotoView,Evidence} from './PhotoEvidence';

export function WorkspaceControls({open,toggle,active=false}){
 const [mode,setMode]=useState(localStorage.architectureTheme||'light');
 const [widths,resize]=useState([+localStorage.flowLeft||265,+localStorage.flowRight||320]);
 const menu=useRef<HTMLDetailsElement>(null);
 const choose=(action:()=>void)=>{menu.current?.removeAttribute('open');action()};
 useEffect(()=>{
 const mq=matchMedia('(prefers-color-scheme: dark)');
 const apply=()=>document.documentElement.dataset.theme=(mode==='system'?mq.matches?'dark':'light':mode);
 apply();localStorage.architectureTheme=mode;mq.addEventListener('change',apply);return()=>mq.removeEventListener('change',apply)
 },[mode]);
 useEffect(()=>{widths.forEach((w,i)=>{document.documentElement.style.setProperty(i?'--right':'--left',w+'px');localStorage[i?'flowRight':'flowLeft']=w})},[widths]);
 return <details className="workTools" data-active={active||undefined} ref={menu}><summary><SlidersHorizontal size={16}/> Tools</summary><div className="workToolsMenu">
 <button onClick={()=>choose(toggle)}>Assistant</button>
 <button onClick={()=>choose(()=>open('Compare properties'))}>Compare properties</button>
 <button onClick={()=>choose(()=>open('Analytics'))}>Analytics</button>
 <button onClick={()=>choose(()=>open('Upload folder'))}>Upload folder</button>
 <label>Appearance<select aria-label="Theme" value={mode} onChange={e=>setMode(e.target.value)}>{['light','dark','system'].map(v=><option key={v}>{v}</option>)}</select></label>
 {widths.map((w,i)=><label key={i}>{i?'Calendar width':'Clients width'}<input type="range" min="245" max="420" value={w} onDoubleClick={()=>resize([265,320])} onChange={e=>resize(widths.map((x,j)=>i===j?+e.target.value:x))}/></label>)}
 <button onClick={()=>resize([265,320])}>Reset layout</button></div></details>
}
export function Inspector({items,photo,close}){
 const ref=useRef<HTMLDialogElement>(null);
 const [index,move]=useState(Math.max(0,items.findIndex(m=>m.id===photo.id))),[zoom,scale]=useState(1);
 const current=items[index]||photo;
 const [ratio,setRatio]=useState(1);
 const viewport=useRef<HTMLDivElement>(null);
 const pointers=useRef(new Map<number,{x:number,y:number}>());
 const distance=()=>{const [a,b]=Array.from(pointers.current.values());return b?Math.hypot(a.x-b.x,a.y-b.y):0};
 function drag(e:React.PointerEvent<HTMLDivElement>){
  const last=pointers.current.get(e.pointerId);
  if(!last)return;
  const before=distance();
  pointers.current.set(e.pointerId,{x:e.clientX,y:e.clientY});
  if(before>0){const ratio=distance()/before;scale(z=>Math.min(6,Math.max(1,z*ratio)))}
  else e.currentTarget.scrollBy(last.x-e.clientX,last.y-e.clientY)
 }
 useEffect(()=>{if(zoom===1)viewport.current?.scrollTo(0,0)},[zoom,index]);
 useEffect(()=>{const dialog=ref.current;dialog.showModal();return()=>dialog.close()},[]);
 function step(n){move(i=>(i+n+items.length)%items.length);scale(1)}
 return <dialog ref={ref} className="inspect" aria-label="Photograph inspection" onCancel={e=>{e.preventDefault();close()}} onKeyDown={e=>{if(e.key==='+'||e.key==='=')scale(z=>Math.min(6,z+.5));if(e.key==='-')scale(z=>Math.max(1,z-.5));if(e.key==='0')scale(1);if(e.key==='ArrowLeft')step(-1);if(e.key==='ArrowRight')step(1)}}>
 <button onClick={close}>Close</button><button onClick={()=>step(-1)}>Previous</button><button onClick={()=>step(1)}>Next</button>
 <button aria-label="Zoom out" onClick={()=>scale(Math.max(1,zoom-.5))}>−</button><button onClick={()=>scale(1)}>Fit</button><button aria-label="Zoom in" onClick={()=>scale(Math.min(6,zoom+.5))}>+</button>
 <span role="status">{index+1} / {items.length} · {Math.round(zoom*100)}%</span>
 <div ref={viewport} onLoadCapture={e=>{const img=e.target as HTMLImageElement;if(img.naturalHeight)setRatio(img.naturalWidth/img.naturalHeight)}} className="photoViewport" tabIndex={0} aria-label="Pan photograph by dragging. Pinch or use plus and minus to zoom."
 onPointerDown={e=>{if((e.target as HTMLElement).closest('button'))return;e.currentTarget.setPointerCapture(e.pointerId);pointers.current.set(e.pointerId,{x:e.clientX,y:e.clientY})}}
 onPointerMove={drag} onLostPointerCapture={e=>pointers.current.delete(e.pointerId)} onPointerCancel={e=>pointers.current.delete(e.pointerId)}
 onDragStart={e=>e.preventDefault()}><div style={{width:100*zoom+'%', ['--zoom' as any]:zoom,['--ratio' as any]:ratio}}><PhotoView photo={current} marked={false}/></div></div>
 <p>{current.site} · {current.origin} · {current.date} · {current.landmark}</p><Evidence photo={current} full/></dialog>
}
export function Compare({d,select,ask}){
 const [ids,pick]=useState<string[]>([]),[photo,show]=useState<any>();
 const sites=d.sites.filter(s=>ids.includes(s.id));
 return <><select aria-label="Add property" value="" onChange={e=>pick([...ids,e.target.value])}><option disabled value="">Choose properties</option>{d.sites.filter(s=>!ids.includes(s.id)).map(s=><option key={s.id} value={s.id}>{s.id} · {s.name}</option>)}</select>
 {sites.length>=2&&<button onClick={()=>ask('Compare '+ids.join(' and '))}>Ask assistant</button>}
 <div style={{overflow:'auto'}}><table className="compare"><tbody><tr><th>Property</th>{sites.map(s=><td key={s.id}>{s.id}<button onClick={()=>select(s)}>Map</button><button onClick={()=>pick(ids.filter(i=>i!==s.id))}>Remove</button></td>)}</tr>
 {['name','area','dimensions','status','price','price per area','interests','meetings','photos','landmark','visual observations'].map(k=>{
 const values=sites.map(s=>{const images=d.photos.filter(m=>m.site===s.id);return ({'price per area':s.price&&s.area?s.price/s.area:null,interests:Object.keys(s.interests).length,meetings:d.meetings.filter(m=>m.site===s.id).length,photos:images,landmark:images.map(m=>m.landmark).filter(Boolean).join(', '),'visual observations':images[0]?.features?.summary}[k]??s[k])});
 return <tr key={k} className={new Set(values).size>1?'diff':''}><th>{k}</th>{values.map((v,i)=><td key={i}>{Array.isArray(v)?v.length?v.map(m=><button key={m.id} onClick={()=>show(m)}><img width="80" alt="Inspect property" src={media(m)}/></button>):'None':v===0?'0':v||'Unavailable'}</td>)}</tr>})}</tbody></table></div>
 {photo&&<Inspector photo={photo} items={d.photos.filter(m=>m.site===photo.site)} close={()=>show(null)}/>}</>
}
