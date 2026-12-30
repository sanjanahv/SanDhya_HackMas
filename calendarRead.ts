
export function normalizeEvents(events, clients, meetings,calendarId='primary') {
  const norm = (v) =>
    String(v || "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, " ")
      .trim();
  return events
    .filter((e) => e.status !== "cancelled" && e.start)
    .map((e) => {
      const saved = meetings.find((x) => x.googleId === e.id && (x.calendarId||'primary')===calendarId);
      const props = e.extendedProperties?.private || {};
      const words =
        " " +
        norm(
          [
            e.summary,
            e.description,
            ...(e.attendees || []).map((a) => a.displayName),
          ].join(" "),
        ) +
        " ";
      const matched = clients.filter(
        (c) =>
          words.includes(" " + norm(c.name) + " ") ||
          (c.email &&
            (e.attendees || []).some(
              (a) => a.email?.toLowerCase() === c.email.toLowerCase(),
            )),
      );
      const client =
        saved?.client ||
        props.flowClient ||
        (matched.length === 1 ? matched[0].id : "");
      const start = e.start.dateTime ? new Date(e.start.dateTime) : null;
      const end = e.end?.dateTime ? new Date(e.end.dateTime) : null;
      const local=(value:Date)=>{
        const parts=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(value);
        const part=(type)=>parts.find(p=>p.type===type)?.value;
        return `${part('year')}-${part('month')}-${part('day')}T${part('hour')}:${part('minute')}`;
      };
      return {
        id: saved?.id || "google-" + e.id,
        googleId: e.id,
        calendarId,
        recurringEventId:e.recurringEventId||null,
        external: !saved,
        origin: "Google Calendar",
        client,
        site: saved?.site || props.flowSite || "",
        title: saved && e.summary?.endsWith(" · "+saved.site) ? e.summary.slice(0,-saved.site.length-3) : e.summary || "Busy",
        notes: saved?.notes || e.description || "",
        location:e.location||'',
        time: start
          ? local(start)
          : e.start.date + "T00:00",
        allDay: !start,
        end: end ? local(end) : e.end?.date || null,
        timezone: 'Asia/Kolkata',
        completed: saved?.completed,
        outcome: saved?.outcome,
        link: e.htmlLink,
        updated: e.updated,
      };
    });
}
