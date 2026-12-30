import { VoiceAssistant } from "./VoiceAssistant";
import React, { useState } from "react";
import {
  CalendarDays,
  ChevronRight,
  ArrowRight,
} from "lucide-react";
import { fmt, hour } from "./api";
const hue = {
  Confirmed: "Sold",
  Rejected: "Available",
  "Continue meeting": "Reserved",
  Enquiry: "Enquiry",
  Closed: "Available",
  New: "Enquiry",
};
export function Stage({ value }) {
  return (
    <span className={"badge stage " + (hue[value] || "Available")}>
      <i />
      {value || "New"}
    </span>
  );
}
function full(iso) {
  return fmt(iso, {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}
export function Answer({
  a,
  open,
  select,
  client,
  clientRow,
  site,
  choose,
  search,
  go,
  children, v, data,
}) {
  const [count, more] = useState(6);
  return (
    <>
      <div className="answerBox">
        <div className="row">
          <small>
            {a.source} {a.engine && "· " + a.engine}
          </small>
        </div>
        <h3>{a.text}</h3>
        {a.projects?.map((p) => (
          <p key={p.id}>
            {p.name} · {p.completed || "Open"}
          </p>
        ))}
        {a.warning && <p>{a.warning}</p>}
        <VoiceAssistant v={v} data={data} inline />
      </div>
      {children}
      {a.draft && (
        <button
          className="primary"
          onClick={() =>
            open(a.draft.id ? "Edit meeting" : "Schedule meeting", {
              id: crypto.randomUUID(),
              ...a.draft,
            })
          }
        >
          Review {a.verb === "cancel" ? "cancellation" : "meeting"}{" "}
          <ArrowRight />
        </button>
      )}
      {a.events?.map((e) => (
        <div className="appt" key={e.id}>
          <div className="dateTile">
            <b>{fmt(e.time, { day: "2-digit" })}</b>
            <small>{fmt(e.time, { month: "short" })}</small>
          </div>
          <div>
            <b>{e.title}</b>
            <small>{full(e.time)}</small>
            <strong>
              {e.allDay ? "All day" : hour(e.time)} · {e.phase}
            </strong>
            <small>
              {client(e.client)?.name} {e.site} · {e.origin || "Workspace"}
            </small>
            {e.notes && <p>{e.notes}</p>}
            {e.outcome && <Stage value={e.outcome} />}
            <div>
              {e.external ? (
                e.link?.startsWith("https://") && (
                  <a href={e.link} target="_blank">
                    Open Google Calendar ↗
                  </a>
                )
              ) : (
                <button
                  onClick={() => {
                    choose(e.time.slice(0, 10));
                    open("Edit meeting", e);
                  }}
                >
                  View meeting <ChevronRight />
                </button>
              )}
            </div>
          </div>
        </div>
      ))}
      {a.changes?.map((x, i) => (
        <section key={i}>
          <b>
            {x.action} · {x.title}
          </b>
          <small>
            {client(x.client)?.name} {x.site}
          </small>
          <p>
            {x.previous && x.previous !== x.time
              ? full(x.previous) + " " + hour(x.previous) + " → "
              : ""}
            {full(x.time)} · {hour(x.time)}
          </p>
          <small>
            Updated {full(x.at)} · {hour(x.at)}
          </small>
        </section>
      ))}
      {a.clients
        ?.slice(0, count)
        .map(client)
        .filter(Boolean)
        .map((c) =>
          a.duplicates ? (
            <button className="site" key={c.id} onClick={() => open("Client profile",c)}>
              {c.name} · {c.stage} · {c.id.slice(-6)}
            </button>
          ) : a.kind === "clarify" ? (
            <button
              key={c.id}
              className="site"
              onClick={() => {
                let n = c.name
                  .split(" ")
                  .find((w) => a.query.toLowerCase().includes(w.toLowerCase()));
                search(
                  { preventDefault() {} },
                  n
                    ? a.query.replace(
                        new RegExp("\\b" + n + "\\b", "i"),
                        c.name,
                      )
                    : c.name,
                );
              }}
            >
              {c.name} <ChevronRight />
            </button>
          ) : (
            clientRow(c)
          ),
        )}
      {a.sites
        ?.slice(0, count)
        .map(site)
        .filter(Boolean)
        .map((t) => (
          <button className="site" key={t.id} onClick={() => select(t)}>
            <div>
              <b>
                {t.id} · Site {t.number}
              </b>
              <small>
                {t.name} · {t.record} m²
              </small>
              {a.clients?.length === 1 && t.interests[a.clients[0]] && (
                <small>Client · {t.interests[a.clients[0]]}</small>
              )}
            </div>
            <span className={"badge " + t.status}>{t.status}</span>
          </button>
        ))}
      {Math.max(a.clients?.length || 0, a.sites?.length || 0) > count && (
        <button onClick={() => more(count + 15)}>Show more</button>
      )}
    </>
  );
}
