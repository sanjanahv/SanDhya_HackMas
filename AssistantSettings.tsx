import React, { useState } from "react";
import { api } from "./api";

const key = "flow.assistant";
export function options() {
  try {
    return JSON.parse(sessionStorage.getItem(key) || "{}") || {};
  } catch {
    return {};
  }
}
export function resetOptions() {
  sessionStorage.removeItem(key);
}

export async function recordQuestion(setListener, submit, note, busy) {
  let stream: MediaStream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const mimeType = ["audio/webm", "audio/mp4", "audio/ogg"].find((x) =>
      MediaRecorder.isTypeSupported(x),
    );
    if (!mimeType) throw Error();
    const mic = new MediaRecorder(stream, { mimeType });
    const chunks: Blob[] = [];
    let cancelled = false;
    const stop = () => {
      if (mic.state === "recording") mic.stop();
      stream.getTracks().forEach((t) => t.stop());
    };
    const abort = () => {
      cancelled = true;
      stop();
    };
    mic.ondataavailable = (e) => chunks.push(e.data);
    mic.onerror = () => {
      abort();
      note("Recording failed. Type your question.");
    };
    mic.onstop = async () => {
      clearTimeout(limit);
      stop();
      setListener(null);
      if (cancelled) return;
      const form = new FormData();
      form.append(
        "file",
        new Blob(chunks, { type: mimeType }),
        "question." + mimeType.split("/")[1],
      );
      busy("Transcribing…");
      try {
        const { text } = await api("transcribe", form);
        if (!text) throw Error("No speech detected. Please try again.");
        await submit(text);
      } catch (e) {
        note(e.message);
      } finally {
        busy("");
      }
    };
    mic.start();
    const limit = setTimeout(stop, 20000);
    setListener({ stop, abort });
  } catch {
    stream?.getTracks().forEach((t) => t.stop());
    note("Recording unavailable. Check microphone access or type a question.");
  }
}

export function AssistantSettings({ d, data, note }) {
  const [prefs, setPrefs] = useState(options),
    [draft, edit] = useState<any>({}),
    [history, load] = useState<any[]>([]),
    [saving, setSaving] = useState(false);
  if (!d.assistantVersion)
    return (
      <p>
        Restart FlowFiles to enable the updated assistant, projects and history.
      </p>
    );
  const person = (id) => d.clients.find((c) => c.id === id)?.name || id;
  const summary = (r) =>
    [
      r.name,
      r.site,
      person(r.client),
      r.status,
      r.time?.replace("T", " "),
      r.outcome,
      r.completed,
    ]
      .filter(Boolean)
      .join(" · ");
  async function refresh() {
    try {
      load(await api("history"));
    } catch (e) {
      note(e.message);
    }
  }
  async function save() {
    setSaving(true);
    try {
      data(await api("project", draft));
      edit({});
      await refresh();
      note("Project saved");
    } catch (e) {
      note(e.message);
    } finally {
      setSaving(false);
    }
  }
  return (
    <section className="assistantSettings">
      <details>
        <summary>Assistant settings</summary>
        <p role="status">
          {d.cloudReady && Object.values(prefs).some(Boolean) && d.cloudStatus?.startsWith("Configured") ? "Cloud-assisted AI enabled" : "Local AI"}
          {" · "}{d.cloudStatus}
        </p>
        {!d.cloudReady ? (
          <p>
             Local mode. Cloud options require server configuration and an explicit daily request budget.
          </p>
        ) : (
          <>
            <p>
               Optional for this tab. Enabled features send the listed data to
              OpenAI and may incur API charges. Only share data you have
              permission to use.
               Provider retention policies still apply. A request cap limits attempts, not exact currency spend.
            </p>
            {Object.entries({
              language: "Question routing · question text",
              vision: "Visual review · question and up to 8 photos",
              voice: "AI voice · recording up to 20 seconds and answer text",
            }).map(([k, label]) => (
              <label key={k}>
                <input
                  type="checkbox"
                  checked={prefs[k] === true}
                  onChange={(e) => {
                    const next = { ...prefs, [k]: e.target.checked };
                    sessionStorage.setItem(key, JSON.stringify(next));
                    setPrefs(next);
                  }}
                />
                {label}
              </label>
            ))}
          </>
        )}
      </details>
      <details>
        <summary>Projects ({d.projects.length})</summary>
        {d.projects.map((p) => (
          <button key={p.id} className="outline" onClick={() => edit(p)}>
            {p.name} · {p.completed || "Open"}
          </button>
        ))}
        <label>
          Project name
          <input
            maxLength={100}
            value={draft.name || ""}
            onChange={(e) => edit({ ...draft, name: e.target.value })}
          />
        </label>
        <label>
          Completion date (blank for open projects)
          <input
            type="date"
            value={draft.completed || ""}
            onChange={(e) => edit({ ...draft, completed: e.target.value })}
          />
        </label>
        <button
          className="primary"
          disabled={saving || !draft.name?.trim()}
          onClick={save}
        >
          {draft.id ? "Save changes" : "Add project"}
        </button>
        {draft.id && <button onClick={() => edit({})}>Cancel</button>}
      </details>
      <details
        onToggle={(e) => {
          if (e.currentTarget.open) refresh();
        }}
      >
        <summary>Activity history</summary>
        <p>Latest 200 recorded changes · Bengaluru time</p>
        {!history.length && <p>No recorded changes yet.</p>}
        {history.map((h) => (
          <div key={h.seq}>
            <strong>
              {h.kind} · {h.event}
            </strong>
            <br />
            {h.at.replace("T", " ").slice(0, 19)} · {h.record.slice(0, 12)}
            <p>
              {[summary(h.before), summary(h.after)]
                .filter(Boolean)
                .join(" → ")}
            </p>
            {Object.entries({ ...h.before.interests, ...h.after.interests })
              .filter(
                ([id]) => h.before.interests?.[id] !== h.after.interests?.[id],
              )
              .map(([id]) => (
                <p key={id}>
                  {person(id)} · {h.before.interests?.[id] || "—"} →{" "}
                  {h.after.interests?.[id] || "—"}
                </p>
              ))}
          </div>
        ))}
      </details>
    </section>
  );
}
