import {CalendarConnection,flushCalendar} from './CalendarConnection';
import {ClientWorkspace} from './ClientWorkspace';
import {BulkPhotos} from './BulkPhotos';
import {calendarConnection} from './api';
import {
  AssistantSettings,
  options,
  resetOptions,
} from "./AssistantSettings";
import { Conversation } from "./Conversation";
import {CalendarTools} from "./CalendarTools";
import "./calendar-tools.css";
import { checkAnswer } from "./checkAnswer";
import { useVoiceSession } from "./useVoiceSession";
import { VoiceAssistant } from "./VoiceAssistant";
import React, { useEffect, useState } from "react";
import { Evidence, PhotoView } from "./PhotoEvidence";
import { useModalFocus } from './useModalFocus';
import { createRoot } from "react-dom/client";
import {
  Layers3,
  Search,
  Mic,
  Camera,
  FolderUp,
  Users,
  Plus,
  CalendarDays,
  ChevronRight,
  ChevronLeft,
  X,
  Map as MapIcon,
  Images,
  ArrowRight,
  LogOut,
  Pencil,
  Clock,
  MapPin,
  Mail,
  Phone,
  Trash2,
  Check,
  Cloud,
  Expand,
} from "lucide-react";
import { SiteMap } from "./Map";
import Import from "./Import";
import { api, media, date, fmt, hour, colors, connect, sync } from "./api";
import "./style.css";
import { AskBar, PhotoDock } from "./Workspace";
import "./workspace.css";
import { Answer, Stage } from "./Answer";
import { googleWindow } from "./api";
const logo = (
  <div className="logo">
    <em>
      <Layers3 size={25} />
    </em>
    <div>
      REAL ESTATE<small>PROPERTY WORKSPACE</small>
    </div>
  </div>
);
const initials = (c) =>
  c.name
    .split(" ")
    .map((n) => n[0])
    .slice(0, 2)
    .join("");
const badge = (s) =>
  s ? (
    <span className={"badge " + s.status}>
      <i style={{ background: colors[s.status] }} />
      {s.status}
    </span>
  ) : null;
import {Inspector,Compare,WorkspaceControls} from './WorkspaceControls';
import './premium.css';
import './architecture.css';
const Dashboard=React.lazy(()=>import('./Dashboard'));
function App() {
  const [rail,setRail]=useState(false);
  const [inspect,setInspect]=useState(false);
  const [d, data] = useState<any>(),
    [user, login] = useState(localStorage.flow || ""),
    [tab, go] = useState("Map"),
    [filter, find] = useState(""),
    [preview, previewPhoto] = useState(""),
    [bucket, setBucket] = useState("All"),
    [q, type] = useState(""),
    [msg, note] = useState(""),
    [day, choose] = useState(date()),
    [modal, show] = useState(""),
    [item, set] = useState<any>({}),
    [jobs, progress] = useState<any>(),
    [results, hits] = useState<any>(),
    [answer, setAnswer] = useState<any>(),
    [context, remember] = useState<any>({}),
    [focus, fly] = useState(null),
    [geoRequest, showGeo] = useState<any>(),
    [linked, link] = useState(false),
    [pending, busy] = useState(""),
    [marked, mark] = useState(true),
    [saving, savingNow] = useState(false);
  const geoContext = React.useRef<any>({});
  function reviewLocation(kind,id) {
    finishClose();
    go('Map');
    showGeo({kind,id});
  }
  const searchSequence = React.useRef(0);
  const [turns, logTurns] = useState<{query:string,text:string}[]>([]);
  const thread = React.useRef(crypto.randomUUID().replaceAll("-", ""));
  const searchAbort=React.useRef<AbortController>(null);
  const v=useVoiceSession({
    enabled:!!d && (user || d.deploymentMode==="production") && (!modal || ["Workspace answer","Search results"].includes(modal)),
    ask:text=>search({preventDefault(){}},text,true),
    cancel:()=>{searchAbort.current?.abort();searchSequence.current++;busy("")},
    type:value=>{finishClose();type(value);requestAnimationFrame(()=>document.getElementById("query")?.focus())},
    clear:()=>{finishClose();clearConversation()}
  });
  function clearConversation() {
    const previous = thread.current;
    thread.current = crypto.randomUUID().replaceAll("-", "");
    searchSequence.current++;
    logTurns([]);
    remember({});
    setAnswer(null);
    showGeo(null);
    busy("");
    hits(null);
    type("");
    v.forget();
    void api("forget", {thread:previous}).catch(() => note("Tab cleared. Server session expires after inactivity."));
  }
  const modalRef = React.useRef(modal);
  modalRef.current = modal;
  useEffect(() => {
    if (!turns.length) return;
    const expiry = window.setTimeout(() => {
      if (["Workspace answer", "Search results"].includes(modalRef.current)) finishClose();
      clearConversation();
    }, 900000);
    return () => window.clearTimeout(expiry);
  }, [turns]);
  useModalFocus(modal, close);
  const dismissal = React.useRef<number>(undefined);
  const [closing, setClosing] = useState(false);
  function open(m, r: any = {}) {
    if(!["Workspace answer","Search results"].includes(m))v.close();
    setInspect(false);
    window.clearTimeout(dismissal.current);
    setClosing(false);
    if (m === "Client profile") remember({ id: r.id });
    if (m === "Property details") remember({ site: r.id, id: r.client });
    if (m === "Photograph")
      remember({ photo: r.id, site: r.site, id: r.client, visualIds: [r.id] });
    set({ ...r });
    show(m);
    note("");
    mark(true);
  }
  function finishClose() {
    window.clearTimeout(dismissal.current);
    show("");
    setClosing(false);
  }
  function close() {
    v.close();
    note("");
    if (
      !document.querySelector(".shade") ||
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    ) {
      show("");
      return;
    }
    setClosing(true);
    window.clearTimeout(dismissal.current);
    // Fail safe if the browser suspends CSS animations in the background.
    dismissal.current = window.setTimeout(finishClose, 750);
  }
  async function refresh() {
    try {
      data(await api("state"));
      return true;
    } catch (e) {
      note(e.message);
      return false;
    }
  }
  async function refreshUploads() {
    if (!(await refresh())) return false;
    // Drop the filter that preceded the upload, preserving any newer search.
    hits(current => current === results && modalRef.current !== "Search results" ? null : current);
    return true;
  }
  useEffect(() => {
    refresh();
    window.onkeydown = (e) => {
      if (e.key === "Escape" && !document.querySelector("dialog[open]")) close();
    };
  }, []);
  async function save(kind, row, del = false) {
    data(await api("change", { kind, row, delete: del }));
  }
  const select = React.useCallback((s) => {
    go("Map");
    showGeo(current=>current ? {kind:"site",id:s.id} : current);
    open("Property details", s);
    fly(s);
  }, []);
  if (!d)
    return (
      <div className="loading skeleton" role="status">
        {msg || "Opening workspace…"}
        {msg && <button onClick={refresh}>Retry</button>}
      </div>
    );
  const { clients, sites, meetings, photos } = d;
  const client = (id) => clients.find((c) => c.id === id),
    site = (id) => sites.find((s) => s.id === id);
  const now = new Date(),
    past = (e) => !!e.completed || new Date(e.time) <= now;
  const history = meetings.slice().sort((a, b) => a.time.localeCompare(b.time));
  const latest = (c) =>
    history
      .filter((e) => past(e) && e.client === c.id)
      .map((e) => e.completed || e.time)
      .sort()
      .at(-1);
  const dayObj = new Date(day + "T12:00"),
    month = dayObj.getMonth(),
    year = dayObj.getFullYear();
  const events = history.filter((e) => e.time.startsWith(day));
  const loginAs = (email) => {
    localStorage.flow = email;
    login(email);
  };
  if (!user && d.deploymentMode !== 'production')
    return (
      <main className="login architecture-entry">
        <div className="architecture-hero">
          <div className="architecture-hero-top">{logo}<span>WEST BENGALURU / FIELD WORKSPACE</span></div>
          <div className="architecture-scene" aria-hidden="true">
            {Array.from({length: 5}, (_, index) => (
              <div className={'architecture-slab architecture-slab-' + index + (photos[index] ? '' : ' architecture-slab-empty')} key={index} style={photos[index] ? {backgroundImage:`url(${media(photos[index], '')})`} : undefined} />
            ))}
          </div>
          <div className="architecture-hero-copy">
            <span className="architecture-kicker">LAND / PEOPLE / PLACES</span>
            <h1><span>Every plot</span><span>has a story.</span><span>Keep it in view.</span></h1>
            <p>Explore property records, visual evidence and visits in one workspace.</p>
          </div>
          <div className="architecture-hero-footer"><span>01 / PROPERTY WORKSPACE</span><span>REAL ESTATE INTELLIGENCE</span></div>
        </div>
        <section className="architecture-access">
          <div className="architecture-access-head"><span className="architecture-kicker">THE WORKSPACE</span><span>02 / ACCESS</span></div>
          <h2>See the full picture.</h2>
          <p>Bring property records, people and places together in one clear view.</p>
          <button
            type="button"
            className="primary architecture-demo-button"
            onClick={() => loginAs("demo@flowfiles.local")}
          >
            Explore demo account <ArrowRight />
          </button>
          <div className="architecture-feature-list">
            <div><MapPin /><span><strong>Explore the map</strong><small>See parcels, locations and visual evidence.</small></span><b>01</b></div>
            <div><Users /><span><strong>Follow every relationship</strong><small>Keep client activity and visits in context.</small></span><b>02</b></div>
            <div><Search /><span><strong>Find the answer</strong><small>Search the workspace in plain language.</small></span><b>03</b></div>
          </div>
          <small className="architecture-demo-note">Local demo / fictional records</small>
        </section>
      </main>
    );
  function meeting(c = "", s = "") {
    open("Schedule meeting", {
      id: crypto.randomUUID(),
      client: c,
      site: s,
      title: "Site visit",
      time: day + "T10:00",
      notes: "",
    });
  }
  function event(e) {
    return (
      <button
        key={e.id}
        className={"event " + (past(e) ? "past" : "")}
        onClick={() => open("Edit meeting", e)}
      >
        <div>
          <small>
            {hour(e.time)} · {fmt(e.time)}
          </small>
          <strong>{e.title}</strong>
          {!e.completed && (
            <small>{past(e) ? "Awaiting outcome" : "Scheduled"}</small>
          )}
          {e.outcome && (
            <b className="done">
              <Check />
              {e.outcome}
            </b>
          )}
          <span>
            {client(e.client)?.name} · {e.site}
          </span>
          {e.notes && <p>{e.notes}</p>}
        </div>
        <ChevronRight />
      </button>
    );
  }
  function avatar(c) {
    return (
      <em className={"avatar c" + (clients.indexOf(c) % 5)}>{initials(c)}</em>
    );
  }
  function clientRow(c) {
    let s =
        sites.find((s) => s.client === c.id) ||
        sites.find((s) => s.interests[c.id]),
      time = latest(c);
    return (
      <button
        key={c.id}
        className="client"
        onClick={() => open("Client profile", c)}
      >
        {avatar(c)}
        <div>
          <b>{c.name}</b>
          <small>{s ? s.id + " · " + s.name : "No site linked"}</small>
          <Stage value={c.stage} />
        </div>
        <time>{time ? fmt(time) : "New"}</time>
      </button>
    );
  }

  async function search(e, query = q, fromVoice = false) {
    e.preventDefault();
    if (!query.trim()) {
      hits(null);
      return;
    }
    if (modal === "Workspace answer" || modal === "Search results")
      finishClose();
    v.begin(fromVoice);
    searchAbort.current?.abort();
    const controller=searchAbort.current=new AbortController();
    const seq = ++searchSequence.current;
    const session = {...context, geo:geoContext.current, thread:thread.current, voice:fromVoice, responseLanguage:fromVoice?v.o.reply:"auto"};
    busy("Checking records…");
    type(query);
    try {
      let a = checkAnswer(
        query,
        d,
        await api("ask", { q: query, context:session, cloud: options() },controller.signal),
      );
      if (seq !== searchSequence.current) return;
      if (
        linked &&
        (a.hasCalendar || ["calendar", "changes"].includes(a.kind))
      ) {
        try {
          const google = await googleWindow(d);
          if(seq!==searchSequence.current)return;
          a = checkAnswer(
            query,
            d,
            await api("ask", {
              q: query,
              context:session,
              google,
              cloud: a.engine?.startsWith("OpenAI") ? { language: true } : {},
            },controller.signal),
          );
        } catch {
          a.warning =
            "Google Calendar could not be refreshed. Showing local records only.";
          a.text =
            "Google Calendar is unavailable. Local records only. " + a.text;
        }
      }
      if (seq !== searchSequence.current) return;
      if (
        a.missingClient ||
        a.kind === "clarify" ||
        (a.clients?.length > 1 && a.sites?.length !== 1) ||
        (a.sites?.length > 1 && a.clients?.length !== 1)
      )
        remember({});
      else {
        const photo =
          a.photos?.length === 1
            ? photos.find((p) => p.id === a.photos[0].id)
            : null;
        const id =
          (a.clients?.length === 1 ? a.clients[0] : null) ||
          photo?.client ||
          (a.events?.length === 1 ? a.events[0].client : null);
        const selected =
          (a.sites?.length === 1 ? a.sites[0] : null) || photo?.site;
        const same =
          (!!id &&
            id === context.id &&
            (!selected || selected === context.site)) ||
          (!id && !!selected && selected === context.site);
        remember({
          ...(same ? context : {}),
          ...(id ? { id } : {}),
          ...(selected ? { site: selected } : {}),
          ...(photo ? { photo: photo.id } : {}),
          ...(a.kind === 'visual' ? {visualIds: a.photos?.map((p) => p.id)} : {}),
          ...(a.kind === "history" && selected ? { sale: true } : {}),
        });
      }
      if (a.events?.length) choose(a.events[0].time.slice(0, 10));
      if(a.geographic)showGeo(a.geographic);
      else if (a.sites?.length === 1) {
        showGeo(current=>current ? {kind:"site",id:a.sites[0]} : current);
        fly({ ...site(a.sites[0]) });
      }
      if (a.cloudStatus && d.cloudStatus !== a.cloudStatus) data(current => ({...current, cloudStatus:a.cloudStatus}));
      logTurns(old => [...old.slice(-19), {query, text:a.text}]);
      setAnswer(a);
      v.result(a);
      hits(a.kind === "visual" ? a.photos : null);
      go(rail && a.kind!=="visual" ? "Calendar" : "Map");
      if (!rail || a.kind==="visual") open(a.kind === "visual" ? "Search results" : "Workspace answer");
    } catch (e) {
      if (seq === searchSequence.current) { v.stop("Idle"); if(fromVoice)v.error("Could not retrieve records. Please retry."); else note(e.message); }
    } finally {
      if (seq === searchSequence.current) busy("");
    }
  }
  function conversation() {
    function inspect(kind, id) {
      const row = d[kind].find(r => r.id === id);
      if (!row) return note("This record is unavailable. Refresh your search.");
      if (kind === "sites") return select(row);
      open({meetings:"Edit meeting",photos:"Photograph",clients:"Client profile"}[kind],row);
    }
    async function decide(decision) {
      v.forget();
      const current = thread.current;
      const token = answer.preview.token;
      const decisionSeq=searchSequence.current;
      let text;
      try {
        const result = await api("decision", {thread:current, token, decision});
        text = result.text;
        if (!result.cancelled) await refresh();
      } catch (error) {
        text = error.message + " Check the calendar before preparing another preview.";
      }
      if (current !== thread.current) return;
      if(answer?.preview?.token===token && searchSequence.current===decisionSeq)
        v.sync({...answer,preview:null,text});
      setAnswer(a => a?.preview?.token === token ? {...a, preview:null, text} : a);
      logTurns(old => [...old.slice(-19), {query:decision, text}]);
    }
    return <Conversation key={answer.preview?.token || answer.query} a={answer} turns={turns}
      clear={() => { finishClose(); clearConversation(); }}
      ask={value => search({preventDefault(){}},value)}
      decide={decide} inspect={inspect} photo={id => inspect("photos",id)} disabled={!!pending}/>;
  }

  function pictures(a) {
    return (
      <div className="grid">
        {a.map((m) => (
          <button key={m.id} onClick={() => open("Photograph", m)}>
            <img
              src={media(m)}
              title={m.landmark}
              alt={m.landmark || m.address}
              loading="lazy"
            />
            <span>{m.site}</span>
          </button>
        ))}
        {!a.length && <p>No photos yet.</p>}
      </div>
    );
  }
  function details(isClient) {
    let c = isClient ? client(item.id) : client(item.client),
      ss = isClient ? sites.filter((s) => s.interests[c.id]) : [site(item.id)],
      ids = ss.map((s) => s.id);
    const a = photos.filter(
      (m) =>
        (m.sites || [m.site]).some(k=>ids.includes(k)) ||
        (isClient &&
          (m.client === item.id || m.referenceClients?.includes(item.id))),
    );
    const ev = history.filter((e) =>
      isClient ? e.client === item.id : e.site === item.id,
    );
    return (
      <>
        <div className="row">
          <h2>{isClient ? c.name : item.id}</h2>
          <button
            className="outline"
            onClick={() =>
              open(isClient ? "Edit client" : "Edit property", item)
            }
          >
            <Pencil /> Edit
          </button>
        </div>
        {isClient ? (
          <div className="profileLine">
            <span>Client status</span>
            <Stage value={c.stage} />
          </div>
        ) : (
          <>
            <h3>Linked clients</h3>
            {Object.entries(ss[0].interests).map(([id, v]) => (
              <button
                key={id}
                className="site"
                onClick={() => open("Client profile", client(id))}
              >
                {client(id)?.name}
                <Stage value={v} />
                <ChevronRight />
              </button>
            ))}
          </>
        )}
        {!isClient && <button className="outline" onClick={()=>reviewLocation("site",item.id)}>Map tools · Inspect boundary</button>}
        {ss.map((s) => (
          <button
            className="site"
            key={s.id}
            onClick={() => (isClient ? select(s) : open("Edit property", s))}
          >
            <MapPin />
            <div>
              <b>
                {s.id} · #{s.number} · {s.name}
              </b>
              <small>
                {isClient && <Stage value={s.interests[c.id]} />}
                {s.lat.toFixed(6)}, {s.lon.toFixed(6)} · {s.record} m²
              </small>
              <small>
                Outline ≈ {s.geo?.m2 ?? s.area} m² ·{" "}
                {Math.abs((s.geo?.m2 ?? s.area) / Number(s.record) - 1) > 0.1
                  ? "Area mismatch · manual check required"
                  : (s.geo?.source || "Outline")+" · verify by survey"}
              </small>
            </div>
            {badge(s)}
          </button>
        ))}
        {c && (
          <section>
            {!isClient && (
              <button onClick={() => open("Client profile", c)}>
                {avatar(c)}
                {c.name}
                <ChevronRight />
              </button>
            )}
            <p>
              {c.email} · {c.phone}
            </p>
            <b>Client notes</b>
            <p>{c.notes || "No notes yet"}</p>
          </section>
        )}
        <h3>
          {isClient ? "Photographs" : "Parcel photographs"}
          {a.length > 0 ? " · " + a.length : ""}
        </h3>
        {a.some((m) => m.demoReference) && (
          <small>
            Listing references reflect client interests. They are not verified
            parcel photos.
          </small>
        )}
        {!isClient && !a.length ? (
          <div className="parcelInfo">
            <p>
              No photograph has been linked to this parcel. Client status pins
              mark approximate listing locations.
            </p>
            <button
              className="outline"
              onClick={() => {
                close();
                go("Map");
                fly({ photoOverview: true });
              }}
            >
              <MapPin />
              View all photo locations
            </button>
          </div>
        ) : (
          pictures(a)
        )}
        <div className="row">
          <h3>Appointments</h3>
          <button className="outline" onClick={() => meeting(c?.id, ids[0])}>
            <Plus />
            Meeting
          </button>
        </div>
        {ev.filter((e) => !past(e)).map(event)}
        {ev.every(past) && <small>No upcoming meetings</small>}
        <h3>Meeting history</h3>
        {ev.filter(past).reverse().map(event)}
        {!ev.length && <p>No meetings recorded.</p>}
      </>
    );
  }
  function editor() {
    const kind = modal.includes("client")
      ? "clients"
      : modal.includes("property")
        ? "sites"
        : "meetings";
    const bind = (k) => ({
      value: item[k] || "",
      onChange: (e) => set({ ...item, [k]: e.target.value }),
    });
    async function submit(del = false, complete = "") {
      const previous = site(item.site);
      const reassign = !!(
        complete &&
        previous?.client &&
        previous.client !== item.client &&
        complete !== "Rejected"
      );
      if (
        reassign &&
        !confirm(
          "This site is linked to " +
            client(previous.client)?.name +
            ". Replace that assignment with this meeting outcome?",
        )
      )
        return;
      savingNow(true);
      try {
        let conflictReviewed=false;
        if(kind==='clients'){
          const matches=await api('clients/duplicates',{id:item.id,name:item.name||'',phone:item.phone||'',email:item.email||''});
          if(matches.length&&!confirm('Possible existing contacts:\n'+matches.map(c=>c.name+' · '+c.reasons.join(', ')).join('\n')+'\nSave this separate record after review?'))return;
        }
        if(kind==='meetings'&&!del&&!complete){
          const check=await api('calendar/conflicts',{time:item.time,end:item.end||null,id:item.id});
          if(check.conflicts.length||check.outsideHours){
            const minutes=item.end?Math.round((Date.parse(item.end)-Date.parse(item.time))/60000):60;
            const slots=minutes>=15&&minutes<=240&&minutes%15===0?await api('calendar/availability?day='+item.time.slice(0,10)+'&duration='+minutes):null;
            const alternatives=slots?.slots.slice(0,3).map(v=>v.time.slice(11)).join(', ');
            const details=check.details.map(c=>c.title+' · '+c.time+' · '+c.overlapMinutes+' minutes overlap').join('\n');
            if(!confirm([item.title+' · '+item.time,details,check.outsideHours?'Outside working hours':'',alternatives?'Other recorded openings: '+alternatives:'', 'Save anyway? Cancel to edit.'].filter(Boolean).join('\n')))return;
            conflictReviewed=true;
          }
        }
        const synchronize = kind === "meetings" && !!(item.googleId || item.syncStatus==="Pending" || (linked && confirm("Sync this appointment and its notes to Google Calendar?")));
        if (complete) {
          data(await api("change", { kind, row: item, complete, reassign, sync: synchronize, syncCalendar: calendarConnection().calendarId }));
          fly({ ...site(item.site) });
        } else data(await api("change", { kind, row: item, delete: del, sync: synchronize, syncCalendar: calendarConnection().calendarId, conflictReviewed }));
        if (synchronize) {
          try {
            await flushCalendar(data);
          } catch {
            note('Saved locally. Calendar sync is pending; reconnect to retry.');
            return;
          }
        }
        if (kind === "meetings") choose(item.time.slice(0, 10));
        close();
      } catch (e) {
        note(e.message);
      } finally {
        savingNow(false);
      }
    }
    return (
      <form
        onSubmit={(e) => {
          e.preventDefault();
          submit();
        }}
      >
        {kind === "clients" ? (
          <>
            <label>
              Full name
              <input required {...bind("name")} />
            </label>
            <label>
              Phone
              <input type="tel" {...bind("phone")} />
            </label>
            <label>
              Email
              <input type="email" {...bind("email")} />
            </label>
            <label>
              Add an enquiry or reserve an available plot
              <select {...bind("site")}>
                <option value="">No additional property</option>
                {sites
                  .filter((s) => !s.interests[item.id] && s.status !== "Sold")
                  .map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.id} · #{s.number} · {s.name}
                    </option>
                  ))}
              </select>
            </label>
          </>
        ) : (
          <>
            {kind === "sites" ? (
              <>
                <h2>
                  {item.id} · {item.name}
                </h2>
                <label>
                  Status
                  <select {...bind("status")}>
                    {Object.keys(colors).map((s) => (
                      <option key={s}>{s}</option>
                    ))}
                  </select>
                </label>
              </>
            ) : (
              <>
                <label>
                  Meeting title
                  <input required {...bind("title")} />
                </label>
                <label>
                  Date and time
                  <input required type="datetime-local" {...bind("time")} />
                </label>
                {kind === 'meetings' && <label>
                  End time (optional; defaults to one hour)
                  <input type="datetime-local" {...bind('end')} />
                </label>}
              </>
            )}
            {kind === "sites" && (
              <>
                <label>Additional client enquiries</label>
                <div className="multiClients">
                  {clients
                    .filter((x) => x.id !== item.client)
                    .map((x) => (
                      <label key={x.id}>
                        <input
                          type="checkbox"
                          checked={!!item.interests?.[x.id]}
                          onChange={(e) => {
                            let links = { ...item.interests };
                            if (e.target.checked) links[x.id] = "Enquiry";
                            else delete links[x.id];
                            set({ ...item, interests: links });
                          }}
                        />
                        {x.name}{" "}
                        {item.interests[x.id] && (
                          <Stage value={item.interests[x.id]} />
                        )}
                      </label>
                    ))}
                </div>
              </>
            )}
            {item.status !== "Available" && (
              <label>
                Client
                <select
                  required={kind === "meetings"}
                  {...bind("client")}
                  onChange={(e) =>
                    set({
                      ...item,
                      client: e.target.value,
                      ...(kind === "meetings"
                        ? {
                            site:
                              sites.find((s) => s.interests[e.target.value])
                                ?.id || "",
                          }
                        : {}),
                    })
                  }
                >
                  <option value="">Select client</option>
                  {clients.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {kind === "meetings" && (
              <label>
                Property
                <select required {...bind("site")}>
                  <option value="">Select site</option>
                  {sites.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.id} · #{s.number} · {s.name}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </>
        )}
        {kind==="meetings"&&<>
          <label>Location<input {...bind("location")}/></label>
          <label>Agreed next steps<textarea {...bind("nextSteps")}/></label>
          <label>Follow-up date<input type="date" {...bind("followUp")}/></label>
          <label>Google pop-up reminder (minutes before, optional). Google handles delivery while the workspace is closed after a successful sync.<input type="number" min="0" max="40320" {...bind("providerMinutes")}/></label>
        </>}
        {kind !== "sites" && (
          <label>
            Notes
            <textarea rows={4} {...bind("notes")} />
          </label>
        )}
        {kind === "meetings" && (
          <small>
            {linked || item.googleId
              ? "Sync with Google Calendar"
              : "Local calendar"}
          </small>
        )}
        <div className="row">
          {modal === "Edit meeting" && (
            <button
              disabled={saving}
              className="danger"
              type="button"
              onClick={() => confirm("Delete this meeting?") && submit(true)}
            >
              <Trash2 />
              Delete
            </button>
          )}
          <button disabled={saving} className="primary">
            <Check />
            Save changes
          </button>
          {modal === "Edit meeting" && (
            <button
              className="primary"
              type="button"
              disabled={saving}
              onClick={(e) => {
                if (e.currentTarget.form.reportValidity()) {
                  set({ ...item, choosing: true });
                  requestAnimationFrame(() =>
                    document
                      .querySelector(".outcomes")
                      ?.scrollIntoView({ block: "nearest" }),
                  );
                }
              }}
            >
              <Check />
              Done
            </button>
          )}
        </div>
        {modal === "Edit meeting" && item.choosing && (
          <div className="outcomes">
            <h3>Client interest</h3>
            <p>
              {client(item.client)?.name} · {item.site} · Site{" "}
              {site(item.site)?.number}
            </p>
            {[
              ["Continue meeting", "Reserved"],
              ["Confirmed", "Sold"],
              ["Rejected", "Available"],
            ].map(([choice, status]) => (
              <button
                disabled={saving}
                type="button"
                key={choice}
                onClick={() => {
                  delete item.choosing;
                  submit(false, choice);
                }}
              >
                {choice}
                {badge({ status })}
              </button>
            ))}
          </div>
        )}
      </form>
    );
  }
  const matches = results
    ?.map((r) => ({ ...photos.find((m) => m.id === r.id), ...r }))
    .filter((m) => m.id);
  const groupFor = (c) =>
    c.stage === "Confirmed"
      ? "Confirmed"
      : ["Continue meeting", "New", "Enquiry"].includes(c.stage)
        ? "In progress"
        : "Inactive";
  const clientList = clients
    .slice()
    .filter((c) => bucket === "All" || groupFor(c) === bucket)
    .sort((a, b) => (latest(b) || "").localeCompare(latest(a) || ""))
    .filter((c) =>
      (
        c.name +
        c.email +
        c.phone +
        sites.filter((s) => s.interests[c.id]).map((s) => s.id + s.name)
      )
        .toLowerCase()
        .includes(filter.toLowerCase()),
    );
  function body() {
    switch (modal) {
      case "Client profile":
        return <>{details(true)}<ClientWorkspace id={item.id} revision={d} open={open} sites={sites} clients={clients}/></>;
      case "Property details":
        return details(false);
      case "Add photograph":
      case "Upload folder":
        return (
          <Import
            folder={modal === "Upload folder"}
            {...{ data: d, save, progress, refreshUploads, close, notify: note }}
          />
        );
      case "Photo library":
        return (
          <>
            <strong>{photos.length} indexed {photos.length === 1 ? "photo" : "photos"}</strong>
            <BulkPhotos photos={photos} sites={sites} refresh={refresh} onError={note}/>
            <p>
              Listing photos show approximate localities. Only confirmed parcel
              links appear on the map.
            </p>
            {pictures(photos)}
          </>
        );
      case "Photograph":
        return (
          <>
            <button onClick={()=>setInspect(true)}>Inspect full screen</button>
            {inspect&&<Inspector items={matches?.some(m=>m.id===item.id)?matches:photos} photo={item} close={()=>setInspect(false)}/>}
            <button className="outline" onClick={()=>reviewLocation("photo",item.id)}>Review location &amp; parcel links</button>
            <PhotoView photo={item} marked={marked} />
            <Evidence photo={item} full />
            <div className="row">
              <button className="outline" onClick={() => mark(!marked)}>
                {marked ? "View original" : "View watermark"}
              </button>
              <a href={media(item, marked ? ".jpg" : "")} target="_blank">
                Full size ↗
              </a>
            </div>
            {item.ref && <a href={media({id:item.id},".jpg")} target="_blank" rel="noreferrer">Legacy display copy · demo date</a>}
            <h3>{item.address}</h3>
            {item.ref && (
              <button
                className="outline"
                onClick={() => {
                  close();
                  go("Map");
                  showGeo(null);
                  fly({ ...item });
                }}
              >
                <MapPin />
                Show approximate location
              </button>
            )}
            {item.ref && item.landmark && (
              <p className="landmark">{item.landmark}</p>
            )}
            {!item.ref && (
              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  const landmark = String(
                    new FormData(e.currentTarget).get("landmark") || "",
                  ).trim();
                  try {
                    data(await api("landmark", { id: item.id, landmark }));
                    set({ ...item, landmark });
                    hits(null);
                    note(
                      "Landmark saved. Search again to see updated matches.",
                    );
                  } catch (err) {
                    note(err.message);
                  }
                }}
              >
                <label>
                  Searchable landmark
                  <input
                    name="landmark"
                    maxLength={160}
                    defaultValue={item.landmark || ""}
                    placeholder="e.g. White temple beside a blue gate"
                  />
                </label>
                <button className="outline">Save landmark</button>
              </form>
            )}
            {item.referenceClients?.map(
              (id) => client(id) && clientRow(client(id)),
            )}
            {!item.ref && (
              <>
                <p>
                  {item.lat}, {item.lon} · {item.origin}
                  <br />
                  {item.date || "Time unknown"}
                  <br />
                  {item.notes}
                </p>
                <button
                  className="outline"
                  onClick={() => {
                    close();
                    go("Map");
                    showGeo(null);
                    if (item.lat != null) fly({ ...item });
                  }}
                >
                  <MapPin />
                  {item.lat == null ? "Location unknown" : "Show coordinates"}
                </button>
              </>
            )}
            {item.ref && <p>{item.notes}</p>}
            {item.sites?.slice(1).map(k=><button key={k} onClick={()=>select(site(k))}>{k} · Confirmed link</button>)}
            {site(item.site) && (
              <button onClick={() => select(site(item.site))}>
                {item.site} ·{" "}
                {client(item.client || site(item.site).client)?.name ||
                  "Available"}
                <ChevronRight />
              </button>
            )}
            {item.objects?.length > 0 && (
              <p>Possible objects · {item.objects.join(", ")}</p>
            )}
            {item.source && (
              <small>
                <a href={item.source} target="_blank">
                  Original property listing ↗
                </a>{" "}
                · Location estimated by listing publisher.
              </small>
            )}
          </>
        );
      case "Workspace answer":
        return (
          <>
            <div className="asked">{answer.query}</div>
            <Answer v={v} data={d}
              {...{
                a: answer,
                open,
                select,
                client,
                clientRow,
                site,
                choose,
                search,
                go,
              }}
            >{conversation()}</Answer>
          </>
        );
      case "Search results":
        return (
          <>
            <h3>“{answer?.query || q}”</h3>
            {answer && (
              <Answer v={v} data={d}
                {...{
                  a: answer,
                  open,
                  select,
                  client,
                  clientRow,
                  site,
                  choose,
                  search,
                  go,
                }}
              >{conversation()}</Answer>
            )}
            <p>
              {matches.length} photos · Only linked sites are highlighted.
              Visual similarity is an estimate.
            </p>
            {clients
              .filter(
                (c) =>
                  q.trim() &&
                  c.name.toLowerCase().includes(q.trim().toLowerCase()),
              )
              .map(clientRow)}
            {!matches.length && <div className="ff-empty" role="status">Try fewer details or inspect similar images.</div>}
            {answer?.morePhotos?.length > 0 && (
              <button
                className="outline"
                onClick={() => {
                  hits([...results, ...answer.morePhotos]);
                  setAnswer({
                    ...answer,
                    morePhotos: [],
                    text: "Showing every photo within your filters, ordered by visual similarity and landmark notes. Lower results may be unrelated.",
                  });
                }}
              >
                Inspect {answer.morePhotos.length} lower-ranked photos · unverified
              </button>
            )}
            {matches.map((m) => {
              let s = site(m.site) || {
                  id: m.site,
                  name: "Reference photo",
                  client: "",
                  status: "Unverified",
                },
                c = client(m.client || s.client || m.referenceClients?.[0]);
              return (
                <section key={m.id}>
                  <button
                    className="result"
                    onClick={() => open("Photograph", m)}
                  >
                    <img
                      src={media(m)}
                      title={m.landmark}
                      alt={m.landmark || m.address}
                      loading="lazy"
                    />
                    <div>
                      <strong>
                        {c?.name || "Unassigned"} · {s.id}
                      </strong>
                      {site(m.site) ? (
                        badge(s)
                      ) : (
                        <small>Listing reference · approximate location</small>
                      )}
                      <small>
                        {m.score == null
                          ? "Record match"
                          : m.category || "Nearest image · ranking score " +
                            m.score.toFixed(3)}
                      </small>
                      {m.evidence && !m.category && <small>{m.evidence.manualNotes ? 'Image ranking + manual landmark notes' : 'Image ranking'} · visual details unverified</small>}
                      {m.demoReference && <small>Fictional demo client interest · parcel link unverified</small>}
                    </div>
                  </button>
                  <Evidence photo={m} />
                  <p>
                    {m.landmark && (
                      <>
                        <b>{m.landmark}</b>
                        <br />
                      </>
                    )}
                    {m.address} · {s.name}
                    <br />
                    {c?.phone} {c?.email}
                    <br />
                    {c?.notes} {m.notes}
                  </p>
                  {m.ref && (
                    <button
                      onClick={() => {
                        close();
                        go("Map");
                        showGeo(null);
                        fly({ ...m });
                      }}
                    >
                      <MapPin />
                      Show approximate location
                    </button>
                  )}
                  {site(m.site) && (
                    <button onClick={() => select(s)}>
                      Locate site <ArrowRight />
                    </button>
                  )}
                </section>
              );
            })}
          </>
        );
      case "Analytics":
        return <React.Suspense fallback={<div className="reportsLoading" role="status"><span>Loading reports…</span><i/><i/><i/></div>}><Dashboard d={d} open={open} select={select}/></React.Suspense>;
      case "Compare properties":
        return <Compare d={d} select={select} ask={q=>search({preventDefault(){}},q)}/>;
      case "Profile":
        return (
          <>
            <h2>{d.deploymentMode === 'production' ? 'Workspace profile' : 'Demo profile'}</h2>
            <p>{user} · {d.deploymentMode === 'production' ? 'Authorized workspace' : 'Demo workspace'}</p>
            <p>
              BDA auction outlines. Photographs are listing references.
              Confirm parcel boundaries against official records.
            </p>
            {!!turns.length && <button className="outline" onClick={clearConversation}>Clear conversation</button>}
            <AssistantSettings d={d} data={data} note={note} />
            {d.deploymentMode === 'production' ? <p>Access and sign-out are managed through your organization’s identity provider.</p> : <button
              className="outline"
              onClick={() => {
                clearConversation();
                resetOptions();
                localStorage.removeItem("flow");
                localStorage.removeItem('flow.calendar-id');
                sessionStorage.removeItem('notify');
                sessionStorage.removeItem('flow.calendar-reminders');
                void api('calendar/disconnect',{}).catch(()=>{}).finally(()=>location.reload());
              }}
            >
              <LogOut />
              Log out
            </button>}
          </>
        );
      case "Calendar connection":
        return <CalendarConnection data={d} onState={data} onLinked={link} onError={note}/>;
      default:
        return editor();
    }
  }
  return (
    <>
      <header>
        {logo}
        <div className="shell-nav" role="group" aria-label="Workspace sections">
          <button className={tab === "Clients" ? "active" : ""} aria-pressed={tab === "Clients"} onClick={() => {setRail(false);go(tab === "Clients" ? "Map" : "Clients")}}><Users /> <span>Clients</span></button>
          <button className={tab === "Map" ? "active" : ""} aria-pressed={tab === "Map"} onClick={() => {setRail(false);go("Map")}}><MapIcon /> <span>Map</span></button>
          <button className={tab === "Calendar" ? "active" : ""} aria-pressed={tab === "Calendar"} onClick={() => {setRail(false);go(tab === "Calendar" ? "Map" : "Calendar")}}><CalendarDays /> <span>Calendar</span></button>
        </div>
        <AskBar
          {...{
            q,
            type:value=>{v.close();type(value)},
            results,
            voice:v.listen,
            settings:v.panel,
            search,
            clients,
            modal,
            pending,
            listener:v.visible,
          }}
          clear={() => {
            clearConversation();
          }}
        />
        <WorkspaceControls open={open} active={rail} toggle={()=>{v.close();setRail(!rail);go(rail?'Calendar':'Assistant')}}/>
        <button
          className="primary"
          title="Add photograph"
          disabled={jobs?.pending > 0}
          onClick={() => open("Add photograph")}
        >
          <Camera />
          <span>Add photograph</span>
        </button>
        <button
          className="upload"
          disabled={jobs?.pending > 0}
          title="Upload folder"
          onClick={() => open("Upload folder")}
        >
          <FolderUp />
          <span>Upload folder</span>
        </button>
        <button className="me" title="Profile" onClick={() => open("Profile")}>
          AK
        </button>
      </header>
      <main className="layout">
        <aside className={"left " + (tab === "Clients" ? "visible" : "")}>
          <div className="row">
            <h2>
              <Users />
              Clients <sup>{clients.length}</sup>
            </h2>
            <button
              className="add"
              title="Add client"
              onClick={() => open("Add client", { id: crypto.randomUUID() })}
            >
              <Plus />
            </button>
          </div>
          <div className="filter">
            <Search />
            <input
              placeholder="Search clients"
              value={filter}
              onChange={(e) => find(e.target.value)}
            />
          </div>
          <div
            className="segments"
            aria-label="Filter clients by status"
            role="group"
          >
            {["All", "Confirmed", "In progress", "Inactive"].map((label, i) => (
              <button
                key={label}
                aria-label={label + " clients"}
                aria-pressed={bucket === label}
                title={label + " clients"}
                onClick={() => setBucket(label)}
              >
                {i !== 0 && <i />}
                {i === 0
                  ? "All"
                  : clients.filter((c) => groupFor(c) === label).length}
              </button>
            ))}
          </div>
          <div className="caption">
            {bucket === "All" ? "Recent interactions" : bucket + " clients"}
          </div>
          <div className="people" key={bucket}>
            {clientList.map(clientRow)}
          </div>
          {!clientList.length && <p>No matching clients</p>}
        </aside>
        <div className="center">
          <SiteMap
            geo={{request:geoRequest, show:showGeo, context:geoContext, refresh}}
            highlighted={preview || matches?.map((m) => m.id).join(",") || ""}
            clients={clients}
            openPhoto={(photo) => open("Photograph", photo)}
            {...{
              sites,
              select,
              photos,
              focus,
              hits: matches?.some((m) => site(m.site))
                ? matches.flatMap((m) => m.sites || [m.site])
                : answer?.sites?.length
                  ? answer.sites
                  : null,
            }}
          />
          <PhotoDock
            previewPhoto={previewPhoto}
            items={matches || photos}
            filtered={!!results}
            open={open}
          />{" "}
        </div>
        <aside className={"right " + (tab === "Calendar" || tab === "Assistant" ? "visible" : "")}>
          {rail?<section className="assistantPanel" aria-busy={!!pending}>
            <div className="assistantIntro">
              <button className="assistantBack" onClick={()=>{v.close();setRail(false);go('Calendar')}}><ChevronLeft/> Calendar</button>
              <span className="architecture-kicker">YOUR WORKSPACE ASSISTANT</span>
              <h2>Ask. Find. Move forward.</h2>
              <p>Search properties, clients and appointments in plain language.</p>
            </div>
            <form className="assistantComposer" onSubmit={e=>search(e)}>
              <label htmlFor="assistant-question">YOUR QUESTION</label>
              <input id="assistant-question" aria-label="Ask about your records" placeholder="Which sites are available?" value={q} onChange={e=>{v.close();type(e.target.value)}}/>
              <div className="assistantActions"><button className="primary" disabled={!!pending}>Ask assistant <ArrowRight/></button><button type="button" onClick={v.listen} aria-label="Microphone"><Mic/></button></div>
            </form>
            {pending && <p role="status" className="assistantPending">{pending}</p>}
            {answer && !modal && <Answer v={v} data={d} {...{a:answer,open,select,client,clientRow,site,choose,search,go}}>{conversation()}</Answer>}
          </section>:null}
          <div style={{display:rail?"none":"contents"}}>
          <div className="row">
            <h2>
              <CalendarDays />
              Calendar
            </h2>
            <button
              className="add"
              title="Schedule meeting"
              onClick={() => meeting()}
            >
              <Plus />
            </button>
          </div>
          <div className="row month">
            <b>{fmt(dayObj, { month: "long", year: "numeric" })}</b>
            {[-1, 1].map((v) => (
              <button
                key={v}
                title={v < 0 ? "Previous month" : "Next month"}
                onClick={() => choose(date(new Date(year, month + v, 1)))}
              >
                {v < 0 ? <ChevronLeft /> : <ChevronRight />}
              </button>
            ))}
          </div>
          <div key={year + "-" + month} className="days">
            {"SMTWTFS".split("").map((k, i) => (
              <small key={i}>{k}</small>
            ))}
            {Array.from(
              {
                length:
                  Math.ceil(
                    (new Date(year, month, 1).getDay() +
                      new Date(year, month + 1, 0).getDate()) /
                      7,
                  ) * 7,
              },
              (_, i) => {
                let dt = new Date(
                    year,
                    month,
                    i + 1 - new Date(year, month, 1).getDay(),
                  ),
                  k = date(dt);
                return (
                  <button
                    key={k}
                    onClick={() => choose(k)}
                    className={
                      (k === day
                        ? "chosen"
                        : dt.getMonth() !== month
                          ? "muted"
                          : k === date()
                            ? "today"
                            : "") +
                      (history.some((e) => e.time.startsWith(k)) ? " dot" : "")
                    }
                  >
                    {dt.getDate()}
                  </button>
                );
              },
            )}
          </div>
          <button className="cloud" onClick={() => open("Calendar connection")}>
            <Cloud />
            {linked ? "Google connected" : "Connect Google Calendar"}
            <ChevronRight />
          </button>
          <div className="row">
            <h3>
              {day === date() ? "Today" : fmt(dayObj)}{" "}
              <sup>{events.length}</sup>
            </h3>
            <button onClick={() => choose(date())}>
              {day === date()
                ? fmt(dayObj, {
                    weekday: "short",
                    day: "numeric",
                    month: "short",
                  })
                : "Today"}
            </button>
          </div>
          <div key={day} className="agendaDay">
            {events.map(event)}
            {!events.length && <p>No meetings scheduled</p>}
          </div>
          <h3>Upcoming</h3>
          {history
            .filter((e) => !past(e) && e.time.slice(0, 10) > day)
            .slice(0, 6)
            .map(event)}
          </div>
          <div style={{display:rail?"none":"contents"}}><CalendarTools day={day} revision={d} onMeeting={id=>{const e=meetings.find(e=>e.id===id);if(e)open('Edit meeting',e);else note('External appointment: open Google Calendar to edit it.');}}
            onSlot={slot=>open('Schedule meeting',{id:crypto.randomUUID(),title:'Site visit',client:'',site:'',notes:'',...slot})}
            onRefresh={async()=>{if(linked){try{const result=await api('calendar/refresh',await googleWindow(d));data(result.state);note('Calendar refreshed from Google.');}catch(e){note(e.message);}}else await refresh();}} onError={note}/>
          </div>
        </aside>
      </main>
      <nav>
        {[
          ["Clients", Users],
          ["Map", MapIcon],
          ["Calendar", CalendarDays],
        ].map(([k, I]: any) => (
          <button
            key={k}
            className={tab === k ? "active" : ""}
            onClick={() => {v.close();if(rail)setRail(false);go(k)}}
          >
            <I />
            {k}
          </button>
        ))}
      </nav>
      {jobs && (
        <div className="job" role="status" aria-busy={!!jobs.pending}>
          <div className="row">
            <b>
              {jobs.pending ? jobs.step || "Indexing" : jobs.failed ? "Processing finished with failures" : "Indexing complete"} · {Math.round(100 * (1 - jobs.pending / jobs.total))}%
            </b>
            {!jobs.pending && (
              <button aria-label="Dismiss indexing summary" onClick={() => progress(null)}>
                <X />
              </button>
            )}
          </div>
          {!jobs.pending && jobs.failedKeys?.length > 0 && (
            <button className="outline" onClick={async () => {
              const remaining = [...jobs.failedKeys];
              const key = remaining.shift();
              progress({...jobs, pending: 1, failed: jobs.failed - 1, step: "Retrying"});
              try {
                await api("job/" + key + "/retry", {});
                let status = "pending";
                while (status === "pending") {
                  await new Promise(resolve => setTimeout(resolve, 600));
                  status = await api("job/" + key);
                }
                if (status === "failed") throw Error("Indexing failed. Original retained.");
                const refreshed = await refreshUploads();
                progress({...jobs, failedKeys: remaining, failed: jobs.failed - 1, refreshFailed: !refreshed,
                  indexed: jobs.indexed + Number(status === "indexed"),
                  duplicates: jobs.duplicates + Number(status === "duplicate")});
              } catch (err) {
                progress(jobs);
                note(err.message);
              }
            }}>Retry failed image</button>
          )}
          <progress value={jobs.total - jobs.pending} max={jobs.total} />
          <small>
            {jobs.total} total · {jobs.indexed} indexed · {jobs.pending} pending
            · {jobs.failed} failed · {jobs.duplicates} duplicates
          </small>
          {!jobs.pending && (jobs.refreshFailed ?
            <button className="outline" onClick={async () => {
              if (await refreshUploads()) progress(current =>
                current === jobs ? {...current, refreshFailed:false} : current);
            }}>Refresh photo library</button> :
            <div>{photos.length} searchable {photos.length === 1 ? "photo" : "photos"} in the library</div>
          )}
          {!jobs.pending && !jobs.refreshFailed && jobs.lastIndexedId && (() => {
            const photo = photos.find(m => m.id === jobs.lastIndexedId);
            return photo?.features && <button className="outline" onClick={() => {
              progress(null);
              open("Photograph",photo);
            }}>View extracted features</button>;
          })()}
        </div>
      )}
      {modal && (
        <div
          className={closing ? "shade leaving" : "shade"}
          onAnimationEnd={(e) => {
            if (
              closing &&
              e.animationName === "ffOut" &&
              e.target === e.currentTarget
            )
              finishClose();
          }}
          onMouseDown={(e) => e.target === e.currentTarget && close()}
        >
          <article key={modal} role="dialog" aria-modal="true" tabIndex={-1} aria-label={modal}>
            <div className="row title">
              <h2>{modal}</h2>
              <button title="Close" onClick={close}>
                <X />
              </button>
            </div>
            {body()}
          </article>
        </div>
      )}
      {!modal && !(rail && answer) && v.visible && <VoiceAssistant v={v} data={d}/>}
      {(pending || msg) && (
          <button className="toast" role="status" aria-live="polite" onClick={() => note("")}>
          {pending && <span className="ff-skeleton" />} {pending || msg} <X />
        </button>
      )}
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
