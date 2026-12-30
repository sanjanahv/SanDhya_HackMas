import { normalizeEvents } from "./calendarRead";
export const base = import.meta.env.VITE_BACKEND || "";
export async function api(path: string, body?: any) {
  const res = await fetch(
    base + "/api/" + path,
    body
      ? {
          method: "POST",
          ...(body instanceof FormData
            ? { body }
            : {
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(body),
              }),
        }
      : {},
  );
  if (!res.ok)
    throw Error(
      (await res.json().catch(() => null))?.detail || "Service unavailable",
    );
  return res.json();
}
export const media = (m, s = "-sm.jpg") => base + "/api/media/" + m.id + s;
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
export async function connect(client_id) {
  const w = window as any;
  if (!w.google?.accounts)
    await script("https://accounts.google.com/gsi/client");
  await new Promise<void>((ok, fail) => {
    w.google.accounts.oauth2
      .initTokenClient({
        client_id,
        scope: "https://www.googleapis.com/auth/calendar.events",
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
  if (!token || expires <= Date.now())
    throw Error("Reconnect Google Calendar first");
  const url =
    "https://www.googleapis.com/calendar/v3/calendars/primary/events" +
    (e.googleId ? "/" + encodeURIComponent(e.googleId) : "");
  const res = await fetch(url, {
    method: remove ? "DELETE" : e.googleId ? "PATCH" : "POST",
    headers: {
      Authorization: "Bearer " + token,
      "Content-Type": "application/json",
    },
    body: remove
      ? undefined
      : JSON.stringify({
          summary: e.title + " · " + e.site,
          description: e.notes,
          extendedProperties: {
            private: { flowClient: e.client, flowSite: e.site },
          },
          start: { dateTime: new Date(e.time).toISOString() },
          end: {
            dateTime: new Date(+new Date(e.time) + 3600000).toISOString(),
          },
        }),
  });
  if (!res.ok)
    throw Error("Google Calendar update failed. Reconnect and try again.");
  if (!remove) e.googleId = (await res.json()).id;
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
        "nextPageToken,items(id,status,start,summary,attendees(email,displayName),extendedProperties,htmlLink,updated)",
    });
    if (page) params.set("pageToken", page);
    const res = await fetch(
      "https://www.googleapis.com/calendar/v3/calendars/primary/events?" +
        params,
      { headers: { Authorization: "Bearer " + token } },
    );
    if (!res.ok) throw Error("Google Calendar unavailable");
    const body = await res.json();
    all.push(...(body.items || []));
    page = body.nextPageToken;
  } while (page);
  return {
    events: normalizeEvents(all, data.clients, data.meetings),
    from: date(from),
    until: date(until),
  };
}
