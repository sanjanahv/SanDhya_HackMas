import React,{useEffect,useState} from 'react';
import {api} from './api';
import {Bell,CalendarCheck,Clock,RefreshCw} from 'lucide-react';

export function CalendarTools({day,revision,onMeeting,onSlot,onRefresh,onError}) {
  const [data,setData]=useState<any>();const [slots,setSlots]=useState<any>();const [duration,setDuration]=useState(60);const [busy,setBusy]=useState(false);
  const [reminders,setReminders]=useState(sessionStorage.getItem('flow.calendar-reminders')==='on');
  async function load(){try{setData(await api('calendar/insights?day='+day));}catch(e){onError(e.message);}}
  useEffect(()=>{void load();setSlots(null);},[day,revision]);
  useEffect(()=>{if(!reminders)return;const timer=setInterval(()=>void load(),60000);return()=>clearInterval(timer);},[reminders,day]);
  async function available(){setBusy(true);try{setSlots(await api(`calendar/availability?day=${day}&duration=${duration}`));}catch(e){onError(e.message);}finally{setBusy(false);}}
  return <section className="calendarTools" aria-label="Calendar intelligence">
    <div className="row"><h3><CalendarCheck size={17}/> Daily briefing</h3><button title="Refresh calendar data" onClick={async()=>{await onRefresh();await load();}}><RefreshCw size={16}/></button></div>
    {!data?<div className="skeleton" role="status" aria-label="Loading briefing"/>:<>
      <p>{data.briefing}</p><small>{data.source}</small>{data.googleRefreshedAt&&<small>Google refreshed {data.googleRefreshedAt.replace('T',' ')}</small>}
      {data.entries.filter(e=>e.conflicts.length).map(e=><button className="conflictNotice" key={e.id} onClick={()=>onMeeting(e.id)}>Overlapping: {e.title}</button>)}
      <details><summary>Meeting summaries · recorded notes</summary>{data.entries.length?data.entries.map(e=><button className="briefingEvent" key={e.id} onClick={()=>onMeeting(e.id)}><b>{e.title} · {e.clientName}</b><small>{e.summary||'No meeting notes recorded.'}</small>{e.outcome&&<small>Outcome: {e.outcome}</small>}</button>):<p>No meetings for this day.</p>}</details>
      <label className="reminderToggle"><input type="checkbox" checked={reminders} onChange={e=>{setReminders(e.target.checked);sessionStorage.setItem('flow.calendar-reminders',e.target.checked?'on':'off');}}/><Bell size={16}/> In-app reminders while open</label>
      {reminders&&<div role="status" aria-live="polite">{data.upcomingReminders.length?data.upcomingReminders.map(e=><button key={e.id} onClick={()=>onMeeting(e.id)}>Within 30 minutes: {e.title}</button>):<small>No meetings start within the next 30 minutes.</small>}</div>}
      {!!data.overdue.length&&<details><summary>{data.overdue.length} past meetings need an outcome</summary>{data.overdue.slice(0,20).map(e=><button className="briefingEvent" key={e.id} onClick={()=>onMeeting(e.id)}>{e.title}<small>{e.time.replace('T',' ')}</small></button>)}</details>}
    </>}
    <details><summary><Clock size={15}/> Find an available slot</summary><label>Duration <select value={duration} onChange={e=>{setDuration(+e.target.value);setSlots(null);}}>{[30,45,60,90,120].map(n=><option key={n} value={n}>{n} minutes</option>)}</select></label><button disabled={busy} onClick={available}>{busy?'Checking…':'Check 9 am – 6 pm'}</button>
      {slots&&<><small>{slots.scope}</small>{slots.slots.length?<div className="slotChoices">{slots.slots.slice(0,12).map(s=><button key={s.time} onClick={()=>onSlot(s)}>{s.time.slice(11)} – {s.end.slice(11)}</button>)}</div>:<p>No free recorded slots in these hours.</p>}<small>{slots.defaultDuration}</small></>}
    </details>
  </section>;
}
