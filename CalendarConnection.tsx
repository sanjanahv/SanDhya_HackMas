import React,{useEffect,useState} from 'react';
import {api,calendarConnection,chooseCalendar,connect,disconnectCalendar,googleWindow,listCalendars,sync} from './api';

export async function flushCalendar(onState:(s:any)=>void){
  for(const operation of await api('calendar-sync')){
    try{
      const result=await sync(operation.row,operation.remove);
      onState(await api('calendar-sync',{id:operation.id,googleId:operation.row.googleId||'',...(result?.updated?{updated:result.updated}:{})}));
    }catch(e){await api('calendar/sync-failure',{id:operation.id,error:'Provider write failed'});throw e;}
  }
}

export function CalendarConnection({data,onState,onLinked,onError}){
  const [connection,setConnection]=useState(calendarConnection());
  const [calendars,setCalendars]=useState<any[]>([]);
  const [busy,setBusy]=useState(false),[status,setStatus]=useState<any>(),[last,setLast]=useState(''),[error,setError]=useState('');
  const update=()=>{setConnection(calendarConnection());void api('calendar/sync-status').then(setStatus).catch(e=>onError(e.message));};
  useEffect(()=>{update();const timer=setInterval(update,60000);window.addEventListener('online',update);window.addEventListener('offline',update);return()=>{clearInterval(timer);window.removeEventListener('online',update);window.removeEventListener('offline',update);};},[]);
  async function action(fn){setBusy(true);setError('');try{await fn();}catch(e){setError(e.message);onError(e.message);}finally{setBusy(false);update();}}
  async function refresh(){
    const result=await api('calendar/refresh',await googleWindow(data));onState(result.state);
    const state=await api('calendar/sync-status');setStatus(state);
    if(state.conflicts.length)throw Error('Review local and Google changes below before retrying.');
    await flushCalendar(onState);
    const final=await api('calendar/refresh',await googleWindow(await api('state')));onState(final.state);
    setLast(new Date().toLocaleString('en-IN'));onLinked(true);
  }
  return <section className="calendarTools" aria-label="Google Calendar connection">
    <h3>Google Calendar</h3><p role="status" aria-live="polite">{busy?'Synchronizing…':error?'Synchronization failed':connection.status}</p>
    {last&&<small>Last successful sync: {last}</small>}
    <small>{status?.pending||0} durable pending operations. Tokens stay in this tab; reconnect after reload.</small>
    <div className="row"><button disabled={busy||!data.google} onClick={()=>action(async()=>{await connect(data.google);setCalendars(await listCalendars());onLinked(true);})}>{connection.status==='Connected'?'Reconnect':'Connect Google'}</button>
    <button disabled={busy||connection.status!=='Connected'} onClick={()=>action(refresh)}>Refresh &amp; retry</button>
    <button disabled={busy||connection.status==='Disconnected'} onClick={()=>action(async()=>{try{await disconnectCalendar();}finally{await api('calendar/disconnect',{});onLinked(false);setLast('');}})}>Disconnect</button></div>
    {!data.google&&<small>Configure GOOGLE_CLIENT_ID to enable Google authorization.</small>}
    {!!calendars.length&&<label>Calendar <select value={connection.calendarId} onChange={e=>{chooseCalendar(e.target.value);update();setLast('');void api('calendar/disconnect',{}).catch(e=>onError(e.message));}}><option value="primary">Primary</option>{calendars.filter(c=>!c.primary).map(c=><option key={c.id} value={c.id}>{c.summary}{!['owner','writer'].includes(c.accessRole)?' (read-only)':''}</option>)}</select></label>}
    {error&&<p role="alert">{error}</p>}
    {status?.conflicts.map(c=><div className="conflictNotice" key={c.id}><b>Changes need review: {c.local.title}</b><p>Local: {c.local.time} – {c.local.end||'one hour'}</p><p>Google: {c.remote?`${c.remote.title} · ${c.remote.time} – ${c.remote.end||'one hour'}`:'Event missing remotely; automatic recreation is blocked.'}</p>{c.remote&&['local','remote'].map(choice=><button key={choice} disabled={busy} onClick={()=>{if(confirm(choice==='local'?'Keep local edits and authorize a provider update on the next retry?':'Replace local scheduling fields with the shown Google version? CRM outcomes and links are kept.'))void action(async()=>onState(await api('calendar/resolve',{id:c.id,revision:c.revision,choice})));}}>Keep {choice==='local'?'local edits':'Google version'}</button>)}</div>)}
    {!!status?.attempts.length&&<details><summary>Recent retry history</summary>{status.attempts.map(a=><p key={a.id}>{a.attempts} failed attempts · {a.at}<small>{a.error}</small></p>)}</details>}
    <small>Recurring events are read as individual occurrences. Review series titles and locations from the seven-day agenda. Change recurrence rules in Google Calendar. Remote writes occur only for explicitly opted-in CRM changes.</small>
  </section>;
}
