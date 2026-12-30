import React, { useEffect, useRef, useState } from "react";
import L from "leaflet";

export function locate(): Promise<any> {
  return new Promise((resolve, reject) => {
    const fail = () =>
      reject(
        Error("Location unavailable. Choose a point or continue without GPS."),
      );
    if (!navigator.geolocation) return fail();
    navigator.geolocation.getCurrentPosition(
      (p) =>
        resolve({
          lat: p.coords.latitude,
          lon: p.coords.longitude,
          accuracy: p.coords.accuracy,
          at: new Date(p.timestamp).toISOString(),
        }),
      fail,
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 },
    );
  });
}

function Picker({ sites, fix, pick }) {
  const el = useRef(null);
  useEffect(() => {
    const map = L.map(el.current, { attributionControl: false });
    const group = L.featureGroup().addTo(map);
    for (const s of sites)
      if (s.geo?.boundary)
        L.geoJSON(s.geo.boundary, { interactive: false }).addTo(group);
    if (fix) {
      L.circleMarker([fix.lat, fix.lon], { radius: 7, color: "#166c68" }).addTo(
        map,
      );
      map.setView([fix.lat, fix.lon], 17);
    } else if (group.getBounds().isValid()) map.fitBounds(group.getBounds());
    else map.fitWorld();
    map.on("click", (e) => pick({ lat: e.latlng.lat, lon: e.latlng.lng }));
    return () => {
      map.remove();
    };
  }, [sites, fix?.lat, fix?.lon]);
  return <div className="geoMini" ref={el} />;
}

export function ImportLocation({ m, file, sites, patch, recheck }) {
  const [picking, toggle] = useState(false),
    [error, tell] = useState("");
  async function check(use: boolean) {
    try {
      const device = use ? await locate() : null;
      const data = await recheck({ cameraAt: m.cameraAt, device });
      patch({ ...data, site: m.site, device, pin: null, ack: false });
      tell("");
    } catch (e) {
      tell(e.message);
    }
  }
  const selected = sites.find((s) => s.id === m.site);
  return (
    <div className="geoImport">
      <small>
        {m.origin} · {m.date || "Time unknown"} {m.evidence?.offset}{" "}
        {m.device && " · Device ±" + Math.round(m.device.accuracy) + " m"}
      </small>
      <div className="geoRow">
        <button type="button" onClick={() => check(true)}>
          {m.device ? "Retry GPS" : "Use current location"}
        </button>
        <button type="button" onClick={() => toggle(!picking)}>
          Select on map
        </button>
        <button type="button" onClick={() => check(false)}>
          Continue without device location
        </button>
      </div>
      {(picking || m.lat != null) && (
        <Picker
          sites={sites}
          fix={m.pin || (m.lat != null ? m : selected)}
          pick={(pin) => patch({ pin })}
        />
      )}
      {m.pin && (
        <small>
          Display pin · {m.pin.lat.toFixed(6)}, {m.pin.lon.toFixed(6)} · Camera
          metadata retained
        </small>
      )}
      {!!m.suggestions?.length && (
        <small>
          Inside {m.suggestions.join(", ")} · Check the subject before linking.
        </small>
      )}
      {error && <small role="alert">{error}</small>}
      {!!m.evidence?.issues?.length && (
        <label>
          <input
            type="checkbox"
            required
            checked={!!m.ack}
            onChange={(e) => patch({ ack: e.target.checked })}
          />
          I reviewed · {m.evidence.issues.join(" · ")}
        </label>
      )}
    </div>
  );
}
