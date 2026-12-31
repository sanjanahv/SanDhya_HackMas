import React, { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "leaflet-rotate";
import {
  Layers,
  Grid3X3,
  MapPin,
  LocateFixed,
  Plus,
  Minus,
  Navigation2,
} from "lucide-react";
import { GeoWorkspace, bounds, outline as siteOutline, edges } from "./GeoWorkspace";
import { colors, media } from "./api";
const pinColors = {
  confirmed: "#12ad75",
  pending: "#ffb91f",
  inactive: "#8492a4",
};
function clientTone(stage: string) {
  if (stage === "Confirmed") return "confirmed";
  if (stage === "Continue meeting" || stage === "Enquiry" || stage === "New")
    return "pending";
  return "inactive";
}
export function SiteMap({
  clients,
  sites,
  select,
  hits,
  focus,
  photos,
  openPhoto,
  highlighted,
  geo,
}) {
  const expanded=!!geo.request;
  const el = useRef(null),
    map = useRef<any>(null);
  const [plan, setPlan] = useState(false),
    [zoom, setZoom] = useState(20);
  const [bearing, rotate] = useState(0),
    [coords, set] = useState(""),
    [offline, error] = useState(false);
  const [compact, setCompact] = useState(() => matchMedia("(max-width: 600px)").matches);
  useEffect(() => {
    const screen = matchMedia("(max-width: 600px)");
    const resize = () => setCompact(screen.matches);
    screen.addEventListener("change", resize);
    return () => screen.removeEventListener("change", resize);
  }, []);
  const [view, setView] = useState(photos.some((m) => m.ref) ? "photos" : "");
  const listings = photos
    .filter((m) => m.ref && Number.isFinite(m.lat) && Number.isFinite(m.lon))
    .sort((a, b) => a.file.localeCompare(b.file, undefined, { numeric: true }));
  const gallery = view === "photos" || view.startsWith("ref:");
  const selected = listings.find((m) => "ref:" + m.ref === view);
  const nearbySites = sites.filter((s) => /visvesvaraya.*4th block/i.test(s.name));
  function fit(
    group = nearbySites.length ? nearbySites : sites.filter((s) => s.polygon?.length || s.geo?.boundary),
  ) {
    if (!group.length || !group.flatMap(edges).length) return;
    map.current.fitBounds(
      group.flatMap(edges),
      {
        paddingTopLeft: [55, 108],
        paddingBottomRight: [66, 198],
        maxZoom: 20,
        animate:
          map.current.getZoom() != null &&
          !matchMedia("(prefers-reduced-motion: reduce)").matches,
        duration: 0.55,
      },
    );
  }
  useEffect(() => {
    const m = (map.current = L.map(el.current, {
      rotate: true,
      rotateControl: false,
      zoomControl: false,
      zoomSnap: 0.25,
      attributionControl: true,
      maxZoom: 21,
      minZoom: 1,
    } as any));
    m.attributionControl.setPrefix(false);
    m.on("moveend", () => {
      let p = m.getCenter();
      set(p.lat.toFixed(5) + "°, " + p.lng.toFixed(5) + "°");
    });
    m.on("zoomend", () => setZoom(m.getZoom()));
    if(sites.some(s=>s.polygon?.length || s.geo?.boundary))fit();else m.fitWorld();
    const obs = new ResizeObserver(() => {
      m.invalidateSize();
    });
    obs.observe(el.current);
    return () => {
      obs.disconnect();
      m.remove();
    };
  }, []);
  useEffect(() => {
    const m = map.current;
    if (plan) return;
    const l = L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
      {
        maxNativeZoom: 19,
        maxZoom: 21,
        attribution: "Esri · Maxar · Earthstar Geographics",
      },
    );
    let failures = 0;
    let loaded = false;
    l.on("tileerror", (event: any) => {
      event.tile?.remove();
      error(true);
      if (++failures >= 2 && !loaded) setPlan(true);
    });
    l.on("tileload", () => { loaded = true; error(false); });
    l.addTo(m);
    const names = L.tileLayer(
      "https://services.arcgisonline.com/ArcGIS/rest/services/Reference/World_Transportation/MapServer/tile/{z}/{y}/{x}",
      {
        maxNativeZoom: 18,
        maxZoom: 21,
        opacity: 0.83,
        attribution: "Esri, HERE, Garmin",
      },
    );
    names.on("tileerror", () => names.remove());
    names.addTo(m);
    return () => {
      l.remove();
      names.remove();
    };
  }, [plan]);
  useEffect(() => {
    if(expanded)return;
    const m=map.current;
    const update=()=>{if(m.getZoom()!=null)geo.context.current={viewport:bounds(m.getBounds())}};
    update();
    m.on("moveend resize",update)
    return ()=>{m.off("moveend resize",update)}
  },[expanded]);
  useEffect(() => {
    const group = L.layerGroup().addTo(map.current);
    if (!expanded && zoom >= 15)
      sites.forEach((s) => {
        if(!s.polygon?.length && !s.geo?.boundary)return;
        const active = !hits || hits.includes(s.id),
          color = colors[s.status];
        const close = zoom >= 18;
        const center = map.current.project([s.lat, s.lon], zoom);
        const points = edges(s).map((pt) => map.current.project(pt, zoom));
        const radius = Math.min(
          ...points.map((pt, i) =>
            L.LineUtil.pointToSegmentDistance(
              center,
              pt,
              points[(i + 1) % points.length],
            ),
          ),
        );
        const label = radius > 38 && active;
        const warning = Math.abs((s.geo?.m2 ?? s.area) / Number(s.record) - 1) > 0.1;
        if (close)
          L.polygon(siteOutline(s), {
            smoothFactor: 0,
            weight: 7,
            color: "#061f30",
            opacity: active ? 0.86 : 0.23,
            fill: false,
            interactive: false,
          }).addTo(group);
        const p = L.polygon(siteOutline(s), {
          smoothFactor: 0,
          weight: close ? 3.5 : 1.5,
          color: close && s.status === "Available" ? "#f0f7ff" : color,
          fillColor: color,
          opacity: active ? 1 : 0.25,
          fillOpacity: active ? (plan ? 0.48 : 0.26) : 0.05,
        }).addTo(group);
        const outline = p.getElement();
        outline?.setAttribute("aria-label", s.id + " · Site " + s.number);
        if (!label && radius > 5 && outline) {
          outline.setAttribute("tabindex", "0");
          outline.setAttribute("role", "button");
          outline.addEventListener("keydown", (e: KeyboardEvent) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              select(s);
            }
          });
        }
        if (active && radius > 22)
          edges(s).forEach((pt) =>
            L.circleMarker(pt, {
              radius: 3.6,
              weight: 2,
              color: "#102635",
              fillColor: "#fff",
              fillOpacity: 1,
              interactive: false,
            }).addTo(group),
          );
        const targets: L.Layer[] = [p];
        if (label)
          targets.push(
            L.marker([s.lat, s.lon], {
              title: s.id + " • " + s.status,
              icon: L.divIcon({
                className: "pinWrap",
                html:
                  '<div class="pin parcelTag" style="--status:' +
                  color +
                  '"><b>#' +
                  String(s.number).replace(/[^0-9a-z/-]/gi, "") +
                  "</b><small>" +
                  (warning ? "Check area" : (s.geo?.m2 ?? s.area) + " m²") +
                  "</small></div>",
                iconAnchor: [36, 20],
                iconSize: [72, 40],
              }),
            }).addTo(group),
          );
        const attached = photos.filter((m) => (m.sites || [m.site]).includes(s.id)).length;
        targets.forEach((target) =>
          target.bindTooltip(
            s.id +
              " · Site " +
              s.number +
              " · " +
              (attached
                ? attached + " linked photo" + (attached === 1 ? "" : "s")
                : "No linked parcel photo") +
              " · " +
              s.status +
              (warning ? " · Area differs from record" : ""),
            { direction: "top", offset: [0, -9] },
          ),
        );
        targets.forEach((x) => x.on("click", () => select(s)));
      });
    return () => {
      group.remove();
    };
  }, [sites, hits, photos, select, zoom, plan, expanded]);
  useEffect(() => {
    if(expanded)return;
    if (focus?.photoOverview) {
      setView("photos");
      setPlan(false);
      return;
    }
    if (focus?.ref) {
      setView("ref:" + focus.ref);
      setPlan(false);
      return;
    }
    if (focus) setView(focus.id || "");
    if(focus && (!Number.isFinite(focus.lat)||!Number.isFinite(focus.lon)))return;
    if (focus)
      map.current.stop().flyTo([focus.lat, focus.lon], 20, {
        duration: 0.6,
        animate: !matchMedia("(prefers-reduced-motion: reduce)").matches,
      });
    if (focus?.origin) {
      const pin = L.circleMarker([focus.lat, focus.lon], {
        radius: 10,
        weight: 4,
        color: "#fff",
        fillColor: "#176afa",
        fillOpacity: 1,
      }).addTo(map.current);
      pin.bindTooltip(
        focus.origin === "Site centre"
          ? "Assigned site centre"
          : "Photo location",
        { permanent: true, direction: "top", offset: [0, -12] },
      );
      return () => {
        pin.remove();
      };
    }
  }, [focus]);
  // A parcel selection and the old gallery view coexist for one render.
  // Do not let the overview interrupt the camera flight to the parcel.
  const previousFocus = useRef<any>(null);
  useEffect(() => {
    const changed = previousFocus.current !== focus;
    previousFocus.current = focus;
    if (expanded || !gallery || (changed && focus && !focus.photoOverview && !focus.ref))
      return;
    if (changed && focus?.ref && focus.ref !== selected?.ref) return;
    if (changed && focus?.photoOverview && selected) return;
    const m = map.current;
    const motion = !matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (selected)
      m.flyTo([selected.lat, selected.lon], 16, {
        animate: motion,
        duration: 0.65,
      });
    else if (listings.length)
      m.fitBounds(
        listings.map((r) => [r.lat, r.lon]),
        {
          paddingTopLeft: [34, 120],
          paddingBottomRight: [62, 190],
          animate: false,
        },
      );
  }, [view, focus]);
  useEffect(() => {
    const m = map.current;
    const group = L.layerGroup().addTo(m);
    if(expanded)return ()=>{group.remove()};
    const people = new Map<string, any>(clients.map((c) => [c.id, c]));
    function linked(item) {
      const confirmed=sites.filter(s=>item.sites?.includes(s.id)).flatMap(s=>Object.keys(s.interests||{}))
      return [...new Set([item.client, ...(confirmed.length?confirmed:item.referenceClients || [])])]
        .map((id) => people.get(id))
        .filter(Boolean);
    }
    const buckets = new Map<string, any[]>();
    for (const r of listings) {
      const key = r.lat + "," + r.lon;
      if (!buckets.has(key)) buckets.set(key, []);
      buckets.get(key).push(r);
    }
    for (const items of buckets.values()) {
      const r = items[0],
        active = items.some((x) => x.ref === selected?.ref);
      const stages = [
        ...new Set<string>(items.flatMap(linked).map((c) => c.stage)),
      ];
      if (!stages.length) stages.push("Unassigned");
      const tones = new Set(stages.map(clientTone));
      const palette = Object.entries(pinColors)
        .filter(([key]) => tones.has(key as keyof typeof pinColors))
        .map(([, color]) => color);
      const face = document.createElement("span");
      face.style.background =
        palette.length === 1
          ? palette[0]
          : "conic-gradient(" +
            palette
              .map(
                (color, i) =>
                  color +
                  " " +
                  (100 * i) / palette.length +
                  "% " +
                  (100 * (i + 1)) / palette.length +
                  "%",
              )
              .join(",") +
            ")";
      if (active) face.classList.add("chosen");
      if (items.length > 1) {
        const count = document.createElement("strong");
        count.textContent = String(items.length);
        face.append(count);
      }
      const icon = L.divIcon({
        className: "refPoint",
        html: face,
        iconSize: [24, 24],
        iconAnchor: [12, 12],
      });
      const pin = L.marker([r.lat, r.lon], {
        icon,
        zIndexOffset: active ? 1500 : 400,
        title:
          stages.join(" / ") +
          " · Approximate · " +
          items.map((x) => x.site).join(", "),
      }).addTo(group);
      const element = pin.getElement();
      element.dataset.photoIds = items.map((x) => x.id).join(",");
      element.dataset.location =
        pin.getLatLng().lat + "," + pin.getLatLng().lng;
      const panel = document.createElement("div");
      panel.className = "photoPlaces";
      const title = document.createElement("b");
      title.textContent = r.geo?.display?.verified ? "Verified location" : r.geo?.display?.source === "User-confirmed pin" ? "User-confirmed pin · unverified" : "Approximate listing location";
      panel.append(title);
      const coords = document.createElement("div");
      coords.textContent =
        r.lat.toFixed(6) + "° · " + r.lon.toFixed(6) + "°";
      panel.append(coords);
      const list = document.createElement("div");
      list.className = "placeList";
      for (const item of [...items].sort(
        (a, b) =>
          Number(b.ref === selected?.ref) - Number(a.ref === selected?.ref),
      )) {
        const btn = document.createElement("button");
        const preview = document.createElement("img");
        preview.src = media(item);
        preview.loading = "lazy";
        preview.alt = "";
        const label = document.createElement("span");
        label.textContent = item.site + " · " + item.area;
        const contacts = linked(item);
        for (const c of contacts) {
          const line = document.createElement("small");
          const dot = document.createElement("i");
          dot.style.backgroundColor = pinColors[clientTone(c.stage)];
          line.append(dot, c.name + " · " + c.stage);
          label.append(line);
        }
        btn.append(preview, label);
        btn.onclick = () => openPhoto(item);
        list.append(btn);
      }
      panel.append(list);
      pin.bindPopup(panel, {
        offset: [0, -6],
        maxWidth: 240,
        autoPanPaddingTopLeft: [15, 106],
        autoPanPaddingBottomRight: [54, 166],
      });
      if (active) pin.openPopup();
      else
        pin.bindTooltip(
          items.length +
            " listing photo" +
            (items.length === 1 ? "" : "s") +
            " · " +
            stages.join(" / "),
          { direction: "top", offset: [0, -12] },
        );
    }
    return () => {
      group.remove();
    };
  }, [view, photos, focus, clients,sites,expanded]);
  useEffect(() => {
    const ids = new Set(highlighted.split(","));
    el.current.querySelectorAll(".refPoint").forEach((pin) => {
      const hit =
        !!highlighted &&
        pin.dataset.photoIds?.split(",").some((id) => ids.has(id));
      pin.classList.toggle("match", hit);
      pin.classList.toggle("dim", !!highlighted && !hit);
    });
  }, [highlighted, view, photos, focus, clients]);
  useEffect(() => {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const reveal = el.current?.animate([{ opacity: 0.56 }, { opacity: 1 }], {
      duration: 320,
      easing: "ease-out",
    });
    return () => reveal?.cancel();
  }, [view, plan]);
  function turn(a) {
    map.current.setBearing(a);
    rotate(a);
  }
  return (
    <>
      <div className={plan ? "map plan" : "map"} ref={el} />
      <div className="mapTop">
        <div className="location">
          <MapPin size={19} />
          <select
            aria-label="Focus on a parcel"
            value={view}
            onChange={(e) => {
              geo.show(null);
              setView(e.target.value);
              if (
                e.target.value === "photos" ||
                e.target.value.startsWith("ref:")
              ) {
                setPlan(false);
                return;
              }
              if (e.target.value === "all") fit(sites);
              else if (!e.target.value) fit();
              else fit([sites.find((s) => s.id === e.target.value)]);
            }}
          >
            <option value="">SMV 4th Block</option>
            <option value="all">All sites</option>
            <option value="photos">
              {compact ? "Approx. pins" : "Photo locations"} · {listings.length}{compact ? "" : " estimates"}
            </option>
            <optgroup label="Approximate photo locations">
              {listings.map((r) => (
                <option key={r.ref} value={"ref:" + r.ref}>
                  {r.site} · {r.area}
                </option>
              ))}
            </optgroup>
            {sites.map((s) => (
              <option key={s.id} value={s.id}>
                {s.id} · #{s.number} · {s.name}
              </option>
            ))}
          </select>
        </div>
        <button
          onClick={() => {
            if (plan) setPlan(false);
            else setPlan(true);
          }}
        >
          <Layers />
          {plan ? "Plan" : "Satellite"}
        </button>
      </div>
      {expanded ? <GeoWorkspace {...{geo,sites,photos,map,select,openPhoto,highlighted,hits}}/> :
        <button className="geoLaunch" onClick={()=>geo.show({})}><MapPin size={16}/>Map tools</button>}
      <div className="legend" hidden={expanded}>
        <span>
          <i style={{ background: pinColors.confirmed }} />
          {gallery ? 'Confirmed' : 'Sold'}
        </span>
        <span title="Continue meeting, enquiry or new">
          <i style={{ background: pinColors.pending }} />
          {gallery ? 'In progress' : 'Reserved'}
        </span>
        <span title="Rejected, closed or unassigned">
          <i style={{ background: pinColors.inactive }} />
          {gallery ? 'Inactive' : 'Available'}
        </span>
      </div>
      <div className="controls">
        <button
          title="Boundary plan"
          aria-pressed={plan}
          onClick={() => setPlan(!plan)}
        >
          <Grid3X3 />
        </button>
        <button
          title="Rotate 45° · double click to reset"
          onClick={() => turn((bearing + 45) % 360)}
          onDoubleClick={() => turn(0)}
        >
          <Navigation2
            style={{ transform: "rotate(" + bearing + "deg)" }}
            fill="#ee644c"
          />
        </button>
        <button
          title="Fit all sites"
          onClick={() => {
            setView("all");
            turn(0);
            fit(sites);
          }}
        >
          <LocateFixed />
        </button>
        <button title="Zoom in" onClick={() => map.current.zoomIn()}>
          <Plus />
        </button>
        <button title="Zoom out" onClick={() => map.current.zoomOut()}>
          <Minus />
        </button>
      </div>
      <span className="coords">
        {plan
          ? "Boundary plan"
          : offline
            ? "Map imagery unavailable"
            : coords}{" "}
        · BDA outlines · Demo statuses
      </span>
    </>
  );
}
