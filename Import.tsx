import React, { useEffect, useRef, useState } from "react";
import { Camera, FolderOpen, Plus, Trash2 } from "lucide-react";
import { ImportLocation, locate, uploadLocation, type DeviceFix } from "./ImportLocation";
import { api } from "./api";
const send = (path, file, info) => {
  let b = new FormData();
  b.set("info", JSON.stringify(info));
  b.set("file", file);
  return api(path, b);
};
const wait = (ms) => new Promise((ok) => setTimeout(ok, ms));
function Thumbnail({ file }) {
  const [src, show] = useState("");
  useEffect(() => {
    const url = URL.createObjectURL(file);
    show(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);
  return src ? (
    <img
      src={src}
      loading="lazy"
      alt={file.name}
      style={{
        width: "100%",
        height: 150,
        objectFit: "contain",
        background: "#edf3f5",
        borderRadius: 10,
      }}
    />
  ) : null;
}
function Preview({ file, m, automatic, device, locality }) {
  const cv = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    let im = new Image(),
      url = URL.createObjectURL(file);
    im.onload = () => {
      let c = cv.current;
      if (!c) return;
      c.width = 900;
      c.height = (900 * im.height) / im.width;
      let ctx = c.getContext("2d");
      ctx.drawImage(im, 0, 0, c.width, c.height);
      ctx.fillStyle = "#091822df";
      ctx.fillRect(0, c.height - 104, 900, 104);
      ctx.fillStyle = "white";
      ctx.font = "bold 23px sans-serif";
      const point = automatic ? device : m.pin || m.evidence?.capture;
      const source = automatic ? (device ? "Device location" : "Awaiting device location")
        : m.pin ? "Manual location" : point ? "Photo location" : "Location unverified";
      ctx.fillText(m.address.trim() || (automatic && locality) || source, 22, c.height - 65, 700);
      ctx.fillStyle = "#64edd0";
      ctx.fillText("Real Estate", 750, c.height - 65);
      ctx.font = "16px sans-serif";
      ctx.fillStyle = "#fff";
      ctx.fillText(
        [
          point?.lat.toFixed(6), point?.lon.toFixed(6),
          automatic && device ? new Date(device.at).toLocaleTimeString() : m.date,
          automatic && device?.accuracy ? "±" + Math.round(device.accuracy) + " m" : "",
          source,
        ].filter(Boolean).join("    "),
        22,
        c.height - 25, 856,
      );
    };
    im.src = url;
    return () => { im.onload = null; URL.revokeObjectURL(url); };
  }, [file, m, automatic, device, locality]);
  return <canvas ref={cv} />;
}
export default function Import({
  folder,
  data,
  save,
  progress,
  refreshUploads,
  close,
  notify,
}) {
  const [list, set] = useState([]),
    [busy, status] = useState(""),
    [stream, video] = useState<MediaStream>(),
    [automatic, setAutomatic] = useState(false),
    [device, setDevice] = useState<DeviceFix | null>(null),
    [locality, setLocality] = useState(""),
    [locating, setLocating] = useState(false),
    [locationError, setLocationError] = useState(""),
    locationRequest = useRef(0),
    cameraRequest = useRef(0),
    [warning, warn] = useState(""),
    [msg, tell] = useState(""),
    cam = useRef<HTMLVideoElement>(null),
    alert = useRef<HTMLParagraphElement>(null),
    alive = useRef(true);
  useEffect(() => {
    if (warning) alert.current?.scrollIntoView({ block: "center" });
  }, [warning]);
  function stop() {
    cameraRequest.current++;
    stream?.getTracks().forEach((t) => t.stop());
    video(undefined);
  }
  async function open() {
    const request = ++cameraRequest.current;
    tell("Requesting camera…");
    try {
      let st = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" }, width: { ideal: 1920 } },
      });
      if (!alive.current || request !== cameraRequest.current) {
        st.getTracks().forEach((t) => t.stop());
        return;
      }
      video(st);
      cam.current.srcObject = st;
    } catch {
      if (alive.current && request === cameraRequest.current)
        tell("Camera unavailable. Allow access or choose an image.");
    }
  }
  useEffect(() => {
    alive.current = true;
    if (!folder) open();
    return () => {
      alive.current = false;
    };
  }, []);
  useEffect(() => () => stream?.getTracks().forEach((t) => t.stop()), [stream]);
  async function capture() {
    let c = document.createElement("canvas"),
      v = cam.current;
    if (!v.videoWidth) return;
    c.width = v.videoWidth;
    c.height = v.videoHeight;
    c.getContext("2d").drawImage(v, 0, 0);
    const cameraAt = new Date().toISOString();
    c.toBlob(
      (b) =>
        load([new File([b], "Capture.jpg", { type: "image/jpeg" })], {
          cameraAt,
        }),
      "image/jpeg",
      0.96,
    );
  }
  async function load(files, extra = {}) {
    stop();
    warn("");
    let batch = [],
      seen = new Set(),
      duplicates = 0,
      failed = 0;
    for (let file of files) {
      status(
        "Checking " +
          (batch.length + failed + duplicates + 1) +
          " / " +
          files.length,
      );
      try {
        let m = await send("check", file, extra);
        if (m.duplicate || seen.has(m.id)) {
          duplicates++;
          continue;
        }
        seen.add(m.id);
        m.address = "";
        Object.assign(m, extra);
        m.client = "";
        m.notes = "";
        batch.push({ file, m, original: m });
      } catch {
        failed++;
      }
    }
    set(batch);
    status("");
    tell(
      batch.length +
        " ready · " +
        duplicates +
        " duplicates · " +
        failed +
        " unreadable",
    );
  }
  function update(i, patch) {
    set(current =>
      current.map((v, j) =>
        j === i || i === -1 ? { ...v, m: { ...v.m, ...patch } } : v,
      ),
    );
  }
  useEffect(() => {
    if (!device) return;
    const controller = new AbortController();
    const {lat, lon} = device;
    api("geo/upload-locality", {lat, lon}, controller.signal)
      .then(r => { if (!controller.signal.aborted) setLocality(r.label); })
      .catch(() => {}); // Coordinates are usable even without a locality name.
    return () => controller.abort();
  }, [device]);
  async function readDevice() {
    const request = ++locationRequest.current;
    setLocationError("");
    setLocating(true);
    setDevice(null);
    setLocality("");
    try {
      const fix = await locate();
      if (!alive.current || request !== locationRequest.current) return null;
      setDevice(fix);
      return fix;
    } catch (error) {
      if (alive.current && request === locationRequest.current) {
        setLocationError(error.message);
        requestAnimationFrame(() => alert.current?.scrollIntoView({block:"center"}));
      }
      return null;
    } finally {
      if (alive.current && request === locationRequest.current) setLocating(false);
    }
  }
  function changeLocationMode(on: boolean) {
    setAutomatic(on);
    warn("");
    if (on) void readDevice();
    else {
      locationRequest.current++;
      setDevice(null);
      setLocality("");
      setLocationError("");
      setLocating(false);
    }
    set(current => current.map(({file, m, original}) => ({
      file, original,
      m: { ...m, ...original, site: m.site, address: m.address, client: m.client,
        notes: m.notes, landmark: m.landmark, device: null, ack: false,
        pin: null, latitude: "", longitude: "" },
    })));
  }
  async function submit(e) {
    e.preventDefault();
    if (busy || !list.length || (automatic && (!device || locating))) return;
    warn("");
    let items;
    try {
      status(automatic ? "Getting the device location for this upload…" : "Checking location…");
      // One new browser reading per explicit batch submission. Never reuse a
      // reading from an earlier capture, a cancelled batch or an earlier save.
      const device = automatic ? await readDevice() : null;
      if (!alive.current) return;
      if (automatic && !device) { status(""); return; }
      items = [];
      for (const item of list) {
        const {m, file} = item;
        const location = uploadLocation(m, device);
        const check = device || location.pin
          ? await send("check", file, location)
          : item.original;
        if (!alive.current) return;
        if (check.id !== m.id) throw Error("File changed. Select the photograph again.");
        const issues = check.evidence.issues;
        const reviewed = m.ack && issues.every(issue => m.evidence.issues.includes(issue));
        items.push({...item, m: {...m, ...location, evidence:check.evidence, suggestions:check.suggestions,
          lat:check.lat, lon:check.lon, accuracy:check.accuracy, origin:check.origin, ack:!!reviewed}});
      }
      if (items.some(({m}) => m.evidence.issues.length && !m.ack)) {
        set(items);
        warn("Review the location warnings below before saving. You can switch to manual entry.");
        status("");
        return;
      }
    } catch (error) {
      warn(error.message || "Could not check the location. Try again or switch to manual entry.");
      status("");
      return;
    }
    status("Saving assignments…");
    try {
      for (let { m } of items)
        if (m.client === "new") {
          const id = crypto.randomUUID();
          await save("clients", {
            id,
            name: m.newName.trim(),
            email: m.newEmail || "",
            phone: m.newPhone.trim(),
            notes: m.newNotes || "",
          });
          m.client = id;
        }
    } catch (err) {
      notify(err.message);
      status("");
      return;
    }
    close();
    let total = items.length,
      indexed = 0,
      lastIndexedId = "",
      refreshFailed = false,
      failed = 0,
      duplicates = 0;
    const failedKeys: string[] = [];
    const updateProgress = (step = "Queued") =>
      progress({
        step,
        refreshFailed,
        failedKeys: [...failedKeys],
        total,
        indexed,
        lastIndexedId,
        failed,
        duplicates,
        pending: total - indexed - failed - duplicates,
      });
    updateProgress();
    for (let { file, m } of items) {
      try {
        let key = await send("add", file, m),
          r = "pending";
        while (r === "pending") {
          await wait(500);
          const state = await api("job/" + key + "?detail=true");
          r = state.status;
          updateProgress(state.step);
        }
        if (r === "indexed") {
          refreshFailed = !(await refreshUploads());
          lastIndexedId = m.id;
          indexed++;
        }
        else if (r === "duplicate") duplicates++;
        else { failed++; failedKeys.push(key); }
      } catch {
        failed++;
      }
      updateProgress();
    }
  }
  const options = data.sites.map((s) => (
    <option key={s.id} value={s.id}>
      {s.id} · #{s.number} · {s.name} · {s.status}
    </option>
  ));
  return (
    <form onSubmit={submit}>
      <video
        style={{ display: stream ? "block" : "none" }}
        ref={cam}
        autoPlay
        muted
        playsInline
      />
      {stream && (
        <button type="button" className="primary" onClick={capture}>
          <Camera />
          Capture
        </button>
      )}
      <div className="uploadLocationMode">
        <label>
          Auto update location
          <input type="checkbox" role="switch" checked={automatic} disabled={!!busy}
            onChange={e => changeLocationMode(e.target.checked)} />
        </label>
        <small>
          {automatic
            ? "Previewing this device’s location. Save & index takes a fresh reading for the entire batch."
            : "Uploading later? Enter each location below after choosing photos. Your device location stays off."}
        </small>
        {automatic && <div className="uploadFix" role="status">
          {locating ? "Getting device location…" : device &&
            <strong>{device.lat.toFixed(6)}, {device.lon.toFixed(6)}
              {device.accuracy ? " · ±" + Math.round(device.accuracy) + " m" : ""}</strong>}
          {!locating && <button type="button" className="outline" disabled={!!busy}
            onClick={() => void readDevice()}>{locationError ? "Retry location" : "Refresh location"}</button>}
        </div>}
      </div>
      <p role="status">{busy || msg}</p>
      {(locationError || warning) && <p ref={alert} className="uploadLocationError" role="alert">{locationError || warning}</p>}
      {!busy && !list.length && (
        <>
          <label className="pick">
            <FolderOpen />
            {folder ? "Choose folder" : "Choose photograph"}
            <input
              hidden
              type="file"
              accept="image/*"
              {...(folder ? { webkitdirectory: "", multiple: true } : {})}
              onChange={(e) => load(Array.from(e.target.files))}
            />
          </label>
          {folder && (
            <label className="pick">
              Select multiple images
              <input
                hidden
                type="file"
                multiple
                accept="image/*"
                onChange={(e) => load(Array.from(e.target.files))}
              />
            </label>
          )}
        </>
      )}
      {!!list.length && (
        <fieldset className="uploadFields" disabled={!!busy}>
          {list.length > 1 && (
            <label>
              Link all to an existing client
              <select
                defaultValue=""
                onChange={(e) => update(-1, { client: e.target.value })}
              >
                <option value="">Choose individually</option>
                {data.clients.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </label>
          )}
          {list.length > 1 && (
            <label>
              Assign all to one site
              <select
                defaultValue=""
                onChange={(e) => update(-1, { site: e.target.value })}
              >
                <option value="">Review individually</option>
                {options}
              </select>
            </label>
          )}
          {list.map(({ file, m }, i) => {
            return (
              <section key={m.id}>
                <div className="row">
                  <b>{file.name}</b>
                  <button
                    type="button"
                    aria-label="Discard"
                    onClick={() => set(list.filter((_, j) => i !== j))}
                  >
                    <Trash2 />
                  </button>
                </div>
                {list.length === 1 ? (
                  <Preview {...{file,m,automatic,device,locality}} />
                ) : (
                  <Thumbnail file={file} />
                )}
                <ImportLocation {...{m,automatic,device,locality,sites:data.sites}} patch={p=>update(i,p)}/>
                <label>
                  Property · Confirm link or keep unassigned
                  <select
                    required
                    value={m.site}
                    onChange={(e) => update(i, { site: e.target.value })}
                  >
                    <option value="">Confirm site manually</option>
                    <option value="pending">
                      No confirmed parcel
                    </option>
                    {options}
                  </select>
                </label>
                <div className="uploadClientChoice">
                  {m.client === "new" ? <strong>Client details</strong> :
                    <label htmlFor={"upload-client-"+m.id}>Client details</label>}
                  <button type="button" className="outline"
                    onClick={() => update(i, {client:m.client === "new" ? "" : "new"})}>
                    {m.client === "new" ? "Choose existing client" : <><Plus size={15}/>Add new client</>}
                  </button>
                </div>
                {m.client !== "new" && (
                  <select
                    id={"upload-client-"+m.id}
                    required
                    value={m.client}
                    onChange={(e) => update(i, { client: e.target.value })}
                  >
                    <option value="">
                      Choose an existing client
                    </option>
                    <option value="new">+ New client</option>
                    {data.clients.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                )}
                {m.client === "new" ? (
                  <fieldset className="uploadNewClient">
                    <legend>New client</legend>
                    <label>
                      Full name
                      <input
                        required
                        pattern=".*\S.*"
                        placeholder="New client name"
                        value={m.newName || ""}
                        onChange={(e) => update(i, { newName: e.target.value })}
                      />
                    </label>
                    <label>
                      Contact number
                      <input
                        required
                        type="tel"
                        autoComplete="tel"
                        pattern="[+]?(?:[ \(\).\-\)]*[0-9]){6,15}[ \)]*"
                        title="Enter a contact number with 6 to 15 digits."
                        value={m.newPhone || ""}
                        onChange={(e) =>
                          update(i, { newPhone: e.target.value })
                        }
                      />
                    </label>
                    <label>
                      Email
                      <input
                        type="email"
                        value={m.newEmail || ""}
                        onChange={(e) =>
                          update(i, { newEmail: e.target.value })
                        }
                      />
                    </label>
                    <label>
                      Client notes
                      <input
                        value={m.newNotes || ""}
                        onChange={(e) =>
                          update(i, { newNotes: e.target.value })
                        }
                      />
                    </label>
                  </fieldset>
                ) : (
                  m.client && (
                    <p>
                      {data.clients.find((c) => c.id === m.client)?.phone} ·{" "}
                      {data.clients.find((c) => c.id === m.client)?.email}
                    </p>
                  )
                )}
                <label>
                  Visible landmark (optional)
                  <input
                    maxLength={160}
                    placeholder="e.g. Water tower behind the fence"
                    value={m.landmark || ""}
                    onChange={(e) => update(i, { landmark: e.target.value })}
                  />
                </label>
                <small className="uploadFeatureHint">Leave this blank to search by detected objects, scene features and visible text after indexing.</small>
                <label>
                  Notes
                  <input
                    value={m.notes}
                    onChange={(e) => update(i, { notes: e.target.value })}
                  />
                </label>
              </section>
            );
          })}
          <div className="row">
            {!folder && (
              <button
                type="button"
                onClick={() => {
                  set([]);
                  warn("");
                  open();
                }}
              >
                Retake
              </button>
            )}
            <button className="primary" disabled={!!busy || (automatic && (!device || locating))}>
              <Plus />
              {busy || ("Save & index " + list.length)}
            </button>
          </div>
        </fieldset>
      )}
    </form>
  );
}
