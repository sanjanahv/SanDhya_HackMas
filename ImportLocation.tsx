import React, { useEffect, useRef, useState } from "react";
import L from "leaflet";

export type DeviceFix = { lat:number; lon:number; accuracy:number | null; at:string };
export function locate(): Promise<DeviceFix> {
  return new Promise((resolve, reject) => {
    const fail = (error?: GeolocationPositionError) => {
      const reason = error?.code === 1 ? "Location permission denied. Allow location in browser and device settings."
        : error?.code === 3 ? "Location request timed out." : "Device location unavailable.";
      reject(Error(reason + " Retry or turn off Auto update location for manual entry."));
    };
    if (!navigator.geolocation) return fail();
    navigator.geolocation.getCurrentPosition(
      (p) => {
        const {latitude:lat, longitude:lon, accuracy}=p.coords;
        if (!Number.isFinite(lat) || !Number.isFinite(lon) || Math.abs(lat)>90 ||
            Math.abs(lon)>180 || (!lat && !lon) || !Number.isFinite(p.timestamp)) return fail();
        resolve({
          lat, lon,
          accuracy: Number.isFinite(accuracy) && accuracy>0 ? accuracy : null,
          at: new Date(p.timestamp).toISOString(),
        });
      },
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

function coordinates(latitude: string, longitude: string) {
  if (!latitude?.trim() && !longitude?.trim()) return null;
  const lat = Number(latitude), lon = Number(longitude);
  if (!latitude?.trim() || !longitude?.trim() || !Number.isFinite(lat) || !Number.isFinite(lon) ||
      Math.abs(lat) > 90 || Math.abs(lon) > 180 || (lat === 0 && lon === 0)) {
    throw Error("Enter both coordinates, with latitude from −90 to 90 and longitude from −180 to 180. The pair 0, 0 is invalid.");
  }
  return {lat, lon};
}

export function uploadLocation(m, device) {
  return {
    cameraAt: m.cameraAt,
    locationMode: device ? "upload" : "manual",
    device,
    pin: device ? null : coordinates(m.latitude, m.longitude),
  };
}

export function ImportLocation({ m, automatic, sites, patch, device, locality }) {
  const [picking, toggle] = useState(false);
  const selected = sites.find((s) => s.id === m.site);
  const capture = m.evidence?.capture;
  function edit(latitude, longitude) {
    let pin = null;
    try { pin = coordinates(latitude, longitude); }
    catch { /* Partial input is validated when the owner saves. */ }
    patch({latitude, longitude, pin, ack:false, suggestions:[], lat:capture?.lat,
      lon:capture?.lon, origin:capture?.source || "No GPS"});
  }
  return (
    <div className="geoImport">
      {automatic && <div className="uploadDevice">
        <strong>{device ? locality || "Device location" : "Waiting for device location"}</strong>
        {device && <small>Device pin · {device.lat.toFixed(6)}, {device.lon.toFixed(6)}
          {device.accuracy ? " · ±" + Math.round(device.accuracy) + " m" : " · accuracy unknown"}</small>}
        {device?.accuracy > 50 && <small>Approximate reading. Check the pin or enter it manually.</small>}
        {locality?.startsWith("Near ") && <small>Approximate locality · © OpenStreetMap contributors</small>}
      </div>}
      {(!automatic || capture) && <small>{capture
        ? "Original photo GPS · " + capture.lat.toFixed(6) + ", " + capture.lon.toFixed(6)
        : "No embedded GPS"} · {m.date || "Capture time unknown"} {m.evidence?.offset}</small>}
      <label>
        Locality / address {automatic && "(optional)"}
        <input value={m.address} onChange={e=>patch({address:e.target.value})}
          placeholder={automatic ? locality || "Optional address or locality" : "Enter the property location"} />
      </label>
      {!automatic && <>
        <small>{capture
          ? "The map uses the photo GPS unless you set a different pin. The original GPS stays on file."
          : "An address saves as text. Enter coordinates or choose a point to place the photo on the map."}</small>
        <div className="uploadCoordinates">
          <label>Latitude
            <input type="number" step="any" min="-90" max="90" placeholder="−90 to 90"
              value={m.latitude ?? ""} required={!!m.longitude}
              onChange={e => edit(e.target.value, m.longitude || "")}/>
          </label>
          <label>Longitude
            <input type="number" step="any" min="-180" max="180" placeholder="−180 to 180"
              value={m.longitude ?? ""} required={!!m.latitude}
              onChange={e => edit(m.latitude || "", e.target.value)}/>
          </label>
        </div>
        <div className="geoRow">
          <button type="button" aria-expanded={picking} onClick={()=>toggle(!picking)}>
            {picking ? "Hide map" : "Select on map"}
          </button>
          {selected?.geo?.pin && <button type="button" onClick={()=>{
            const p=selected.geo.pin;
            edit(String(p.lat),String(p.lon));
          }}>Use selected site pin</button>}
          {(m.latitude || m.longitude) && <button type="button" onClick={()=>edit("","")}>Clear pin</button>}
        </div>
        {picking && <Picker sites={sites} fix={m.pin || capture || selected?.geo?.pin}
          pick={pin => edit(pin.lat.toFixed(7),pin.lon.toFixed(7))}/>}
        {m.pin && <small>Manual pin · {m.pin.lat.toFixed(6)}, {m.pin.lon.toFixed(6)}</small>}
      </>}
      {!!m.suggestions?.length && (!automatic || m.device) && (
        <small>
          Inside {m.suggestions.join(", ")} · Check the subject before linking.
        </small>
      )}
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
