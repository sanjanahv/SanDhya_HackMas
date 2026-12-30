import { synchronizeEvent,calendarId as remoteId } from "./calendarSync";
import { normalizeEvents } from "./calendarRead";
export const base = import.meta.env.VITE_BACKEND || "";
export async function api(path: string, body?: any, signal?: AbortSignal) {
  if (path === 'change' && body?.row) {
    const { phase, choosing, stage, geo, ...row } = body.row;
    if (body.kind === 'meetings') {
      for (const key of ['completed','outcome','googleId','calendarId','recurringEventId','external','origin','link','updated','demo','syncStatus','remoteStatus','lastSyncedAt']) delete row[key];
    }
    body = { ...body, row };
  }
  const res = await fetch(
    base + "/api/" + path,
    body
      ? {
          signal: signal ? AbortSignal.any([signal,AbortSignal.timeout(30000)]) : AbortSignal.timeout(30000),
          method: "POST",
          ...(body instanceof FormData
            ? { body }
            : {
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(body),
              }),
        }
      : { signal: AbortSignal.timeout(30000) },
  );
  if (!res.ok)
    throw Error(
      (await res.json().catch(() => null))?.detail || "Service unavailable",
    );
  return res.json();
}
export const media = (m, s = "-sm.jpg") =>
  s === ".jpg" && m.geo ? base + "/api/geo/footer/" + m.id + "?v=" + m.geo.revision : base + "/api/media/" + m.id + s;
export const date = (d = new Date()) =>
  [
    d.getFullYear(),
    ("0" + (d.getMonth() + 1)).slice(-2),
    ("0" + d.getDate()).slice(-2),
  ].join("-");
export const fmt = (s, opt: any = { day: "numeric", month: "short" }) =>
  new Date(s).toLocaleString("en-IN", opt);
export const hour = (s) =>
  fmt(s, { hour: "numeric", minute: "2-digit", hour12: true });
export const colors = {
  Available: "#8492a4",
  Reserved: "#ffbb23",
  Sold: "#14b780",
};
export function script(url: string) {
  return new Promise<void>((ok, fail) => {
    const s = document.createElement("script");
    s.src = url;
    s.onload = () => ok();
    s.onerror = () => fail(Error("Unable to load Google services"));
    document.head.append(s);
  });
}
let token = "",
  expires = 0;
let selectedCalendar=localStorage.getItem('flow.calendar-id')||'primary';
let authorizedCalendars:any[]=[];
export function calendarConnection(){return {calendarId:selectedCalendar,expires,status:!navigator.onLine?'Offline':!token?'Disconnected':expires<=Date.now()?'Authorization expired':'Connected'};}
export function chooseCalendar(id:string){
  if(id!=='primary'&&!authorizedCalendars.some(c=>c.id===id))throw Error('Choose an authorized calendar');
  selectedCalendar=id;localStorage.setItem('flow.calendar-id',id);
}
export async function listCalendars(){
  if(!token||expires<=Date.now())throw Error('Reconnect Google Calendar first');
  const result=[];let page='';
  do{
    const params=new URLSearchParams({fields:'nextPageToken,items(id,summary,accessRole,primary)',maxResults:'250'});if(page)params.set('pageToken',page);
    const response=await fetch('https://www.googleapis.com/calendar/v3/users/me/calendarList?'+params,{headers:{Authorization:'Bearer '+token},signal:AbortSignal.timeout(15000)});
    if(!response.ok)throw Error('Calendar list unavailable. Reconnect and grant calendar-list read access.');
    const body=await response.json();result.push(...body.items||[]);page=body.nextPageToken||'';
  }while(page);
  authorizedCalendars=result;return result;
}
export async function disconnectCalendar(){
  const prior=token;token='';expires=0;authorizedCalendars=[];chooseCalendar('primary');
  const oauth=(window as any).google?.accounts?.oauth2;
  if(prior&&oauth)await new Promise<void>((resolve,reject)=>oauth.revoke(prior,r=>r.success?resolve():reject(Error('Disconnected locally; revoke app access in your Google account if needed.'))));
}
export async function connect(client_id) {
  const w = window as any;
  if (!w.google?.accounts)
    await script("https://accounts.google.com/gsi/client");
  await new Promise<void>((ok, fail) => {
    w.google.accounts.oauth2
      .initTokenClient({
        client_id,
        scope: "https://www.googleapis.com/auth/calendar.events https://www.googleapis.com/auth/calendar.calendarlist.readonly",
        error_callback: () => fail(Error("Calendar connection cancelled")),
        callback: (r) => {
          if (!r.access_token)
            return fail(Error("Calendar authorization failed"));
          token = r.access_token;
          expires = Date.now() + r.expires_in * 1000;
          ok();
        },
      })
      .requestAccessToken();
  });
}
export async function sync(e, remove) {
  if (!token || expires <= Date.now()) throw Error("Reconnect Google Calendar first");
  const calendarId=e.calendarId||(e.googleId?'primary':selectedCalendar);
  const listed=authorizedCalendars.find(c=>c.id===calendarId);
  if(listed&&!['writer','owner'].includes(listed.accessRole))throw Error('This calendar is read-only. Local changes are pending.');
  const result=await synchronizeEvent({...e,calendarId}, remove, token);
  if(!remove)e.googleId=remoteId(e);
  return result;
}
export async function googleWindow(data) {
  if (!token || expires <= Date.now()) throw Error("Reconnect Google Calendar");
  const from = new Date(),
    until = new Date();
  from.setFullYear(from.getFullYear() - 1);
  until.setFullYear(until.getFullYear() + 1);
  let page = "",
    all = [];
  do {
    const params = new URLSearchParams({
      timeMin: from.toISOString(),
      timeMax: until.toISOString(),
      singleEvents: "true",
      orderBy: "startTime",
      maxResults: "1000",
      fields:
        "nextPageToken,items(id,status,start,end,summary,description,location,recurringEventId,originalStartTime,attendees(email,displayName),extendedProperties,htmlLink,updated)",
    });
    if (page) params.set("pageToken", page);
    const res = await fetch(
      "https://www.googleapis.com/calendar/v3/calendars/"+encodeURIComponent(selectedCalendar)+"/events?" +
        params,
      { headers: { Authorization: "Bearer " + token } },
    );
    if (!res.ok) throw Error("Google Calendar unavailable");
    const body = await res.json();
    all.push(...(body.items || []));
    page = body.nextPageToken;
  } while (page);
  return {
    events: normalizeEvents(all, data.clients, data.meetings,selectedCalendar),
    calendarId:selectedCalendar,
    from: date(from),
    until: date(until),
  };
}

export async function editSeries(event,change?){
 if(calendarConnection().status!=='Connected'||event.calendarId!==selectedCalendar)throw Error('Reconnect and refresh this calendar first.');
 const {seriesRequest}=await import('./series');
 return seriesRequest(selectedCalendar,event.recurringEventId,token,change)
}
