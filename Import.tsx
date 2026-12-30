import React, { useEffect, useRef, useState } from "react";
import { Camera, FolderOpen, Plus, Trash2 } from "lucide-react";
import { ImportLocation, locate } from "./ImportLocation";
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
function Preview({ file, m, site }) {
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
      ctx.fillText(
        (m.address || "Location unverified").slice(0, 43),
        22,
        c.height - 65,
      );
      ctx.fillStyle = "#64edd0";
      ctx.fillText("FlowFiles", 750, c.height - 65);
      ctx.font = "16px sans-serif";
      ctx.fillStyle = "#fff";
      ctx.fillText(
        [
          (m.pin?.lat ?? m.lat)?.toFixed(6),
          (m.pin?.lon ?? m.lon)?.toFixed(6),
          m.date || "Capture time unknown",
          m.pin ? "User pin" : m.origin,
        ].join("    "),
        22,
        c.height - 25,
      );
    };
    im.src = url;
    return () => URL.revokeObjectURL(url);
  }, [file, m, site]);
  return <canvas ref={cv} />;
}
export default function Import({
  folder,
  data,
  save,
  progress,
  refresh,
  close,
  notify,
}) {
  const [list, set] = useState([]),
    [busy, status] = useState(""),
    [stream, video] = useState<MediaStream>(),
    [gps, loc] = useState<any>({}),
    [msg, tell] = useState(""),
    cam = useRef<HTMLVideoElement>(null),
    alive = useRef(true);
  function stop() {
    stream?.getTracks().forEach((t) => t.stop());
    video(undefined);
  }
  async function open() {
    tell("Requesting camera…");
    try {
      let st = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" }, width: { ideal: 1920 } },
      });
      if (!alive.current) {
        st.getTracks().forEach((t) => t.stop());
        return;
      }
      video(st);
      cam.current.srcObject = st;
    } catch {
      tell("Camera unavailable. Allow access or choose an image.");
    }
  }
  useEffect(() => {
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
          device:gps.at?gps:null, cameraAt,
        }),
      "image/jpeg",
      0.96,
    );
  }
  async function load(files, extra = {}) {
    stop();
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
        m.address =
          m.lat != null
            ? await api("address?lat=" + m.lat + "&lon=" + m.lon)
            : "";
        Object.assign(m, extra);
        m.client = "";
        m.notes = "";
        batch.push({ file, m });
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
    set(
      list.map((v, j) =>
        j === i || i === -1 ? { ...v, m: { ...v.m, ...patch } } : v,
      ),
    );
  }
  async function submit(e) {
    e.preventDefault();
    let items = [...list];
    status("Saving assignments…");
    try {
      for (let { m } of items)
        if (m.client === "new") {
          const id = crypto.randomUUID();
          await save("clients", {
            id,
            name: m.newName,
            email: m.newEmail || "",
            phone: m.newPhone,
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
      failed = 0,
      duplicates = 0;
    const failedKeys: string[] = [];
    const updateProgress = (step = "Queued") =>
      progress({
        step,
        failedKeys: [...failedKeys],
        total,
        indexed,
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
        if (r === "indexed") indexed++;
        else if (r === "duplicate") duplicates++;
        else { failed++; failedKeys.push(key); }
      } catch {
        failed++;
      }
      updateProgress();
      await refresh();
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
      {stream && <button type="button" onClick={()=>locate().then((p:any)=>{loc(p); tell("GPS ±"+Math.ceil(p.accuracy)+" m")}).catch(e=>tell(e.message))}>Use current location</button>}
      <p>{busy || msg}</p>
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
        <>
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
            let site = data.sites.find((s) => s.id === m.site);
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
                  <Preview file={file} m={m} site={site} />
                ) : (
                  <Thumbnail file={file} />
                )}
                <small>
                  {m.lat == null
                    ? "No GPS · choose a verified site or keep off map"
                    : m.lat.toFixed(6) +
                      ", " +
                      m.lon.toFixed(6) +
                      " · " +
                      (m.accuracy
                        ? "±" + Math.round(m.accuracy) + " m"
                        : "accuracy unknown")}
                </small>
                <ImportLocation {...{m,file,sites:data.sites}} patch={p=>update(i,p)} recheck={p=>send("check",file,p)}/>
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
                <label>
                  Locality / address
                  <input
                    value={m.address}
                    onChange={(e) => update(i, { address: e.target.value })}
                    placeholder="Enter locality if unknown"
                  />
                </label>
                <label>
                  Client details
                  <select
                    required
                    value={m.client}
                    onChange={(e) => update(i, { client: e.target.value })}
                  >
                    <option value="">
                      Choose an existing client or add one
                    </option>
                    {data.clients.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                    <option value="new">+ New client</option>
                  </select>
                </label>
                {m.client === "new" ? (
                  <fieldset>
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
                      Phone
                      <input
                        required
                        type="tel"
                        pattern=".{6,}"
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
                  open();
                }}
              >
                Retake
              </button>
            )}
            <button className="primary" disabled={!!busy}>
              <Plus />
              Save & index {list.length}
            </button>
          </div>
        </>
      )}
    </form>
  );
}
