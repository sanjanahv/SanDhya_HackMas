import React, { useState } from "react";
import { History, BookOpen, CalendarCheck, ChevronRight } from "lucide-react";
import { media } from "./api";
import "./conversation.css";

export function Conversation({ a, turns, clear, ask, decide, inspect, photo, disabled }) {
  const [editing, edit] = useState(false);
  const [time, updateTime] = useState(a.preview?.time.slice(11,16) || "");
  const [saving, save] = useState(false);
  const labels = { clients:"Client", sites:"Property", meetings:"Meeting", photos:"Photo", projects:"Project" };
  const rows = a.comparison;
  const blocked = saving || disabled;
  async function choose(value) {
    save(true);
    try { await decide(value); } finally { save(false); }
  }
  return <section className="conversation" aria-label="Conversation">
    {!!a.choices?.length && <div className="turnActions">
      {a.choices.map(v => <button type="button" key={v} disabled={blocked} onClick={() => ask(v)}>{v}<ChevronRight size={15}/></button>)}
    </div>}
    {!!a.availability?.length&&<div className="turnActions">{a.availability.map(slot=><button key={slot.time} onClick={()=>ask('Schedule a meeting on '+slot.time.slice(0,10)+' at '+slot.time.slice(11))}>{slot.time.replace('T',' ')} – {slot.end.slice(11)}</button>)}</div>}
    {a.preview && <section className="scheduleReview">
      <strong><CalendarCheck size={18}/> {a.preview.operation==='edit'?'Edit meeting':a.preview.operation==='complete'?'Record outcome':a.preview.operation==='cancel'?'Cancel meeting':a.preview.move ? "Reschedule" : "New meeting"} · Bengaluru time</strong>
      {a.preview.items.map(item => <p key={item.id}>
        <b>{item.name} · {item.site}</b><br/>{item.title}<br/>
        <time>{item.time.replace("T"," ")} – {item.end.slice(0,10) === item.time.slice(0,10) ? item.end.slice(11) : item.end.replace("T"," ")}</time>
      </p>)}
      <small>Local calendar only · Check external calendars separately. Preview expires in 5 minutes.</small>
      {editing && <label>Start time<input type="time" value={time} onChange={e => updateTime(e.target.value)}/></label>}
      <div className="turnActions">
        {editing ? <button className="primary" disabled={!time || blocked} onClick={() => ask("Change it to " + time)}>Update preview</button>
          : <button className="primary" disabled={blocked} onClick={() => choose("confirm")}>Confirm</button>}
        {!a.preview.operation&&<button disabled={blocked} onClick={() => edit(!editing)}>{editing ? "Back" : "Edit"}</button>}
        <button disabled={blocked} onClick={() => choose("cancel")}>Cancel</button>
      </div>
    </section>}
    {rows && <div className="compareScroll" role="region" aria-label="Property comparison" tabIndex={0}>
      <table>
        <thead><tr><th scope="col">Property</th>{rows.map(r => <th scope="col" key={r.id}><button onClick={() => inspect("sites",r.id)}>{r.id}</button></th>)}</tr></thead>
        <tbody>
          <tr><th scope="row">Photos</th>{rows.map(r => <td key={r.id}>{r.photos.length ?
            r.photos.map(id => <button className="comparePhoto" key={id} onClick={() => photo(id)}><img src={media({id})} alt={"Inspect " + r.id}/></button>) : "None linked"}</td>)}</tr>
          {Object.entries({status:"Status",area:"Area · m²",location:"Layout",interested:"Active links",meetings:"Meetings",visual:"Visual clues"}).map(([key,title]) =>
            <tr key={key} className={key===a.focus ? "focusField" : undefined}><th scope="row">{title}</th>{rows.map(r =>
              <td key={r.id}>{key==="visual" ? r.visual.join(", ") || "Unverified" : r[key] ?? "Unknown"}</td>)}</tr>)}
        </tbody>
      </table>
      <small>Visual clues are estimates. Prices and dimensions are unavailable.</small>
    </div>}
    {a.periods?.map(p => <p key={p.label}><b>{p.count}</b> · {p.label}</p>)}
    {rows && <div className="turnActions">
      {["Larger","Available","More interested"].map(x => <button disabled={blocked} key={x} onClick={() => ask(x)}>{x}</button>)}
    </div>}
    {!!a.support?.length && <details>
      <summary><BookOpen size={16}/> View supporting records</summary>
      {a.support.map((e,i) => <div className="sourceRecord" key={i}>
        {["sites","clients","photos","meetings"].includes(e.type) && e.uncertainty !== "Browser calendar relay"
          ? <button onClick={() => inspect(e.type,e.id)}>{labels[e.type]} · {e.id.slice(0,18)} <ChevronRight size={15}/></button>
          : <b>{labels[e.type] || e.type} · {e.id}</b>}
        <small>{e.uncertainty} · {e.fields.join(", ")}</small>
        <small>{e.observed.replace("T"," ")} · v{e.version} · {e.permission}</small>
      </div>)}
    </details>}
    <details>
      <summary><History size={16}/> Conversation ({turns.length})</summary>
      <small>Current tab · Last 20 questions · Clears after 15 minutes of inactivity</small>
      {turns.slice().reverse().map((turn,i) => <div className="turn" key={i}>
        <p><b>You</b> {turn.query}</p><p><b>Assistant</b> {turn.text}</p>
      </div>)}
    </details>
    <button className="forget" disabled={blocked} onClick={clear}>Clear conversation</button>
  </section>;
}
