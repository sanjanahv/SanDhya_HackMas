import { date } from "./api";
export function normalizeEvents(events, clients, meetings) {
  const norm = (v) =>
    String(v || "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, " ")
      .trim();
  return events
    .filter((e) => e.status !== "cancelled" && e.start)
    .map((e) => {
      const saved = meetings.find((x) => x.googleId === e.id);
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
      return {
        id: saved?.id || "google-" + e.id,
        googleId: e.id,
        external: !saved,
        origin: "Google Calendar",
        client,
        site: saved?.site || props.flowSite || "",
        title: e.summary || "Busy",
        notes: saved?.notes || "",
        time: start
          ? date(start) + "T" + start.toTimeString().slice(0, 5)
          : e.start.date + "T00:00",
        allDay: !start,
        end: end ? date(end) + 'T' + end.toTimeString().slice(0,5) : e.end?.date || null,
        timezone: e.start.timeZone || Intl.DateTimeFormat().resolvedOptions().timeZone,
        completed: saved?.completed,
        outcome: saved?.outcome,
        link: e.htmlLink,
        updated: e.updated,
      };
    });
}
