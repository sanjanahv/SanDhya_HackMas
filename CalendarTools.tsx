import React,{useEffect,useState} from 'react';
import {api,editSeries} from './api';
import {Bell,CalendarCheck,Clock,RefreshCw} from 'lucide-react';

export function CalendarTools({day,revision,onMeeting,onSlot,onRefresh,onError}) {
  const [data,setData]=useState<any>();const [slots,setSlots]=useState<any>();const [duration,setDuration]=useState(60);const [busy,setBusy]=useState(false);
  const [lead,setLead]=useState(Number(localStorage.flowLead||30));
  const [policy,setPolicy]=useState<any>();
  const [week,setWeek]=useState(false);
  const agenda=React.useRef<HTMLDialogElement>(null);
  useEffect(()=>{api('calendar/policy').then(setPolicy).catch(e=>onError(e.message))},[]);
  const [reminders,setReminders]=useState(sessionStorage.getItem('flow.calendar-reminders')==='on');
  const sequence=React.useRef(0);
  async function load(){const version=++sequence.current;try{const result=await api('calendar/insights?day='+day+'&lead='+lead);if(version===sequence.current)setData(result)}catch(e){if(version===sequence.current)onError(e.message);}}
  useEffect(()=>{void load();setSlots(null);},[day,revision,lead]);
  useEffect(()=>{if(!reminders)return;const timer=setInterval(()=>void load(),60000);return()=>clearInterval(timer);},[reminders,day,lead,revision]);
  useEffect(()=>{if(reminders&&sessionStorage.notify==='granted'&&window.Notification?.permission==='granted')for(const e of data?.upcomingReminders||[]){const key=e.id+'@'+e.time;if(!localStorage[key]||+localStorage[key]<=Date.now()){try{new Notification('Upcoming appointment',{tag:key});localStorage[key]=Number.MAX_SAFE_INTEGER}catch{sessionStorage.removeItem('notify');onError('Browser notifications unavailable. In-app alerts are still active.');break}}}},[data,reminders]);
  async function available(){setBusy(true);try{setSlots(await api(`calendar/availability?day=${day}&duration=${duration}`));}catch(e){onError(e.message);}finally{setBusy(false);}}
  return <section className="calendarTools" aria-label="Calendar intelligence">
    <div className="row"><h3><CalendarCheck size={17}/> Daily briefing</h3><button title="Refresh calendar data" onClick={async()=>{await onRefresh();await load();}}><RefreshCw size={16}/></button></div>
    {!data?<div className="skeleton" role="status" aria-label="Loading briefing"/>:<>
      <p>{data.briefing}</p>
      {data.next&&<button onClick={()=>onMeeting(data.next.id)}>Next · {data.next.title} · {data.next.time.replace('T',' ')}</button>}
      <details><summary>Follow-ups due · {data.follow.length}</summary>{data.follow.map(e=><button key={e.id} onClick={()=>onMeeting(e.id)}>{e.followUp} · {e.title} · {e.nextSteps}</button>)}</details>
      <details><summary>Recent reminder actions</summary>{data.reminderHistory.map(e=><p key={e.key}>{e.action} · {e.at}</p>)}</details><small>{data.source}</small>{data.googleRefreshedAt&&<small>Google refreshed {data.googleRefreshedAt.replace('T',' ')}</small>}
      {data.entries.filter(e=>e.conflicts.length).map(e=><button className="conflictNotice" key={e.id} onClick={()=>onMeeting(e.id)}>Overlapping: {e.title}</button>)}
      <details><summary>Meeting summaries · recorded notes</summary>{data.entries.length?data.entries.map(e=><button className="briefingEvent" key={e.id} onClick={()=>onMeeting(e.id)}><b>{e.title} · {e.clientName}</b><small>{e.site} · {e.time} · {e.duration?e.duration+" min":"Duration unrecorded"}</small><small>{e.nextSteps} {e.followUp}</small><small>{e.summary||'No meeting notes recorded.'}</small>{e.outcome&&<small>Outcome: {e.outcome}</small>}</button>):<p>No meetings for this day.</p>}</details>
      <button onClick={()=>agenda.current?.showModal()}>Expand schedule</button>
      <dialog ref={agenda} className="expandedSchedule" aria-label="Seven-day schedule">
        <button onClick={()=>agenda.current?.close()}>Close</button><h2>Week from {day} · IST</h2>
        {Array.from({length:7},(_,i)=>{const date=new Date(Date.parse(day)+86400000*i).toISOString().slice(0,10);const rows=data.week.filter(e=>e.time.startsWith(date));return <section key={date}><h3>{date}</h3>
          {!rows.length&&<p>No recorded appointments starting this day</p>}
          {rows.map(e=><button key={e.id} className="briefingEvent" onClick={()=>{agenda.current?.close();onMeeting(e.id)}}>{e.allDay?'All day':e.time.slice(11)} · {e.title} · {e.site} · {e.outcome||e.location||'Scheduled'}</button>)}
          <button onClick={()=>{agenda.current?.close();onSlot({time:date+'T10:00'})}}>Schedule on {date}</button>
        </section>})}
      </dialog>
      <button onClick={()=>setWeek(!week)}>{week?'Close week':'Seven-day agenda'}</button>
      {week&&data.week.map(e=><button className="briefingEvent" key={e.id} onClick={()=>onMeeting(e.id)}>{e.time.replace('T',' ')} · {e.title} · {e.site}</button>)}
      {week&&data.week.filter((e,i,all)=>e.recurringEventId&&all.findIndex(v=>v.recurringEventId===e.recurringEventId)===i).map(e=><SeriesEditor key={e.calendarId+e.recurringEventId} event={e} refresh={onRefresh}/>)}
      <details><summary>Working hours and reminders</summary>
      {policy&&<><fieldset><legend>Working days</legend>{['Mon','Tue','Wed','Thu','Fri','Sat','Sun'].map((name,i)=><label key={name}><input type="checkbox" checked={policy.weekdays.includes(i)} onChange={e=>setPolicy({...policy,weekdays:e.target.checked?[...policy.weekdays,i]:policy.weekdays.filter(d=>d!==i)})}/>{name}</label>)}</fieldset>{['start','end','buffer','breakStart','breakEnd'].map(k=><label key={k}>{k} {k==='buffer'?'minutes':'IST'}<input type={k.startsWith('break')?'time':'number'} value={policy[k]??''} onChange={e=>setPolicy({...policy,[k]:k.startsWith('break')?e.target.value||null:+e.target.value})}/></label>)}<button onClick={()=>api('calendar/policy',policy).then(()=>{setSlots(null);onError('Working hours saved')}).catch(e=>onError(e.message))}>Save policy</button></>}
      <label>Minutes before meeting<input type="number" min="1" max="10080" value={lead} onChange={e=>{const n=Math.min(10080,Math.max(1,+e.target.value));localStorage.flowLead=n;setLead(n)}}/></label>
      <button onClick={async()=>{if('Notification' in window)sessionStorage.notify=await Notification.requestPermission();else onError('Browser notifications unavailable')}}>Enable browser alerts while open</button></details>
      <label className="reminderToggle"><input type="checkbox" checked={reminders} onChange={e=>{setReminders(e.target.checked);sessionStorage.setItem('flow.calendar-reminders',e.target.checked?'on':'off');}}/><Bell size={16}/> In-app reminders while open</label>
      {reminders&&<div role="status" aria-live="polite">{data.upcomingReminders.length?data.upcomingReminders.map(e=><div key={e.id}><button onClick={()=>onMeeting(e.id)}>Within {lead} minutes: {e.title}</button>{['Snooze','Dismiss'].map(action=><button key={action} onClick={()=>api('calendar/reminder',{key:e.id+'@'+e.time,action}).then(()=>{if(action==='Snooze')localStorage[e.id+'@'+e.time]=Date.now()+300000;return load()}).catch(e=>onError(e.message))}>{action==='Snooze'?'Snooze 5 min':action}</button>)}</div>):<small>No meetings start within the next {lead} minutes.</small>}</div>}
      {!!data.overdue.length&&<details><summary>{data.overdue.length} past meetings need an outcome</summary>{data.overdue.slice(0,20).map(e=><button className="briefingEvent" key={e.id} onClick={()=>onMeeting(e.id)}>{e.title}<small>{e.time.replace('T',' ')}</small></button>)}</details>}
    </>}
    <details><summary><Clock size={15}/> Find an available slot</summary><label>Duration <select value={duration} onChange={e=>{setDuration(+e.target.value);setSlots(null);}}>{[30,45,60,90,120].map(n=><option key={n} value={n}>{n} minutes</option>)}</select></label><button disabled={busy} onClick={available}>{busy?'Checking…':'Check working hours'}</button>
      {slots&&<><small>{slots.scope}</small>{slots.slots.length?<div className="slotChoices">{slots.slots.slice(0,12).map(s=><button key={s.time} onClick={()=>onSlot(s)}>{s.time.slice(11)} – {s.end.slice(11)}</button>)}</div>:<p>No free recorded slots in these hours.</p>}<small>{slots.defaultDuration}</small></>}
    </details>
  </section>;
}

function SeriesEditor({event,refresh}){
 const [initial,record]=useState<any>(),[draft,set]=useState<any>(),[busy,wait]=useState(false),[message,notify]=useState('');
 async function run(save=false){
  if(save&&!confirm('Update the entire Google series from '+initial.summary+' ('+initial.location+') to '+draft.summary+' ('+draft.location+')? This affects recurring events in Google Calendar.'))return;
  wait(true);notify('');
  try{
   const current=await editSeries(event,save?draft:undefined);
   record(current);set(current);
   if(save){notify('Google confirmed the series update.');await refresh()}
  }catch(e){notify(e.message);set(null)}finally{wait(false)}
 }
 return <section><button disabled={busy} onClick={()=>run()}>Review series · {event.title}</button>
 {draft&&<><p>{initial.rule}</p>{initial.organizer?<><label>Series title<input maxLength={500} value={draft.summary} onChange={e=>set({...draft,summary:e.target.value})}/></label>
 <label>Series location<input maxLength={500} value={draft.location} onChange={e=>set({...draft,location:e.target.value})}/></label>
 <button disabled={busy} onClick={()=>run(true)}>Update all occurrences</button></>:<p>Only the organizer can edit this series here.</p>}
 <button disabled={busy} onClick={()=>set(null)}>Close</button></>}
 {typeof event.link==='string'&&/^https:\/\/(calendar|www)\.google\.com\//.test(event.link)&&<a href={event.link} target="_blank" rel="noreferrer">Manage recurrence in Google Calendar</a>}
 <p role="status">{message}</p></section>
}
