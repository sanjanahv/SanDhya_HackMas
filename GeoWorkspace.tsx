import React, { useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import {
  Crosshair,
  MapPinned,
  X,
  ChevronDown,
  LocateFixed,
  Undo2,
  Redo2,
  Route,
  Search,
} from "lucide-react";
import { api, base, media, colors } from "./api";
import { locate } from "./ImportLocation";
import "./geo.css";

type Fix = { lat: number; lon: number };
const ll = (p: Fix): L.LatLngTuple => [p.lat, p.lon];
const fix = (p: L.LatLng) => ({ lat: p.lat, lon: p.lng });
const coords = (p: Fix) =>
  p ? p.lat.toFixed(6) + ", " + p.lon.toFixed(6) : "Unknown";
const lengthText = (n: number) =>
  n == null
    ? "Unknown"
    : n < 1000
      ? n.toFixed(1) + " m"
      : (n / 1000).toFixed(2) + " km";
const position = (s) => s?.geo?.pin || s?.geo?.display || s?.geo?.marker;
const xy = (p: Fix) => [p.lon, p.lat];
const polygon = (a: Fix[]) => ({
  type: "Polygon",
  coordinates: [[...a, a[0]].map(xy)],
});
export const bounds = (b: L.LatLngBounds) =>
  polygon(
    [
      b.getNorthWest(),
      b.getNorthEast(),
      b.getSouthEast(),
      b.getSouthWest(),
    ].map(fix),
  );
const closed = (path: Fix[]) => (path.length >= 3 ? [...path, path[0]] : path);
const animated = () => !matchMedia("(prefers-reduced-motion: reduce)").matches;
export function outline(s: any): any {
  const b = s.geo?.boundary;
  return b
    ? L.GeoJSON.coordsToLatLngs(b.coordinates, b.type === "Polygon" ? 1 : 2)
    : s.polygon;
}
export function edges(s: any): any[] {
  return s.geo?.boundary ? outline(s).flat(2) : s.polygon || [];
}
function flight(map, points: Fix[], zoom = 18) {
  if (!points.length) return;
  const small = map.getSize().x < 680,
    pad = small ? [20, 40] : [370, 60];
  const opt: any = {
    paddingTopLeft: pad,
    paddingBottomRight: small ? [36, map.getSize().y * 0.49] : [63, 160],
    animate: animated(),
    duration: 0.68,
    maxZoom: zoom,
  };
  const box = L.latLngBounds(points.map(ll));
  map.stop();
  if (animated()) map.flyToBounds(box, opt);
  else map.fitBounds(box, opt);
}
const title = (t) => String(t).replaceAll("_", " ");
const attribution = (
  <small>
    Partial coverage ·{" "}
    <a
      href="https://www.openstreetmap.org/copyright"
      target="_blank"
      rel="noreferrer"
    >
      © OpenStreetMap contributors
    </a>
  </small>
);

function Measurements({ g }) {
  if (!g) return null;
  return (
    <div className="geoStats">
      <small>Map estimate · WGS84</small>
      {g.m2 != null && (
        <>
          <b>{g.m2.toLocaleString()} m²</b> · {g.ft2.toLocaleString()} ft²
          <small>Perimeter {lengthText(g.perimeter)}</small>
          {g.difference != null && (
            <small className={Math.abs(g.difference) > 10 ? "geoWarn" : ""}>
              {g.difference}% vs recorded{" "}
              {Math.abs(g.difference) > 10 ? "· Review area" : ""}
            </small>
          )}
          {g.sides && (
            <details>
              <summary>Side lengths</summary>
              {g.sides.map((ring, i) => (
                <p key={i}>{ring.map(lengthText).join(" · ")}</p>
              ))}
            </details>
          )}
        </>
      )}
      {g.metres != null && (
        <>
          <b>
            {g.edge ? "Radius" : "Straight-line"} · {g.metres.toFixed(1)} m ·{" "}
            {(g.metres / 1000).toFixed(3)} km
          </b>
          <small>{g.legs?.map(lengthText).join(" + ")}</small>
        </>
      )}
    </div>
  );
}

export function GeoWorkspace({
  map,
  sites,
  photos,
  geo,
  openPhoto,
  select,
  highlighted,
  hits,
}) {
  const req = geo.request;
  const [tab, page] = useState("Explore"),
    [small, fold] = useState(false);
  const [key, pick] = useState(""),
    [photo, pic] = useState(""),
    [ids, filter] = useState(null),
    [chosen, choose] = useState<string[]>([]);
  const [msg, tell] = useState(""),
    [current, gps] = useState<any>(geo.context.current.current);
  const [layers, layer] = useState({
    Parcels: true,
    Labels: true,
    Photos: false,
    Camera: false,
    Accuracy: false,
    Amenities: true,
    Route: true,
    Device: true,
  });
  const [near, places] = useState([]),
    [categories, cats] = useState([]),
    [amenity, category] = useState(""),
    [limit, radius] = useState(2000);
  const [status, state] = useState(""),
    [interest, stage] = useState(""),
    [area, min] = useState(0),
    [verified, only] = useState(false),
    [visual, within] = useState(false);
  const [region, drawn] = useState<any>(null),
    [mode, tool] = useState(""),
    [path, points] = useState<Fix[]>([]),
    [back, past] = useState([]),
    [next, future] = useState([]);
  const [measure, stats] = useState<any>(),
    [pin, move] = useState<Fix>(),
    [search, text] = useState(""),
    [results, found] = useState([]);
  const [review, preview] = useState<any>(),
    [history, revisions] = useState([]),
    [note, reason] = useState(""),
    [ack, accept] = useState(false);
  const [target, link] = useState(""),
    [queue, group] = useState("All"),
    [batch, cluster] = useState([]),
    [stamp, watermark] = useState(false);
  const [route, plan] = useState<any>(),
    [start, here] = useState(false),
    [end, last] = useState(false),
    [road, profile] = useState("");
  const [extent, change] = useState(0),
    [table, rows] = useState([]);
  const [regionSize, setRegionSize] = useState<any>();
  const [scope, setScope] = useState<any>({});
  const controller = useRef<AbortController>(null);
  const input = useMemo(() => {
    const payload: any = {
      ...scope,
      status,
      interest,
      minArea: area,
      verified,
      conditions: [
        ...(scope.conditions || []),
        ...(amenity ? [{ category: amenity, radius: limit }] : []),
      ],
    };
    if (visual) {
      const matched = new Set(highlighted.split(","));
      const previous = scope.ids ? new Set(scope.ids) : null;
      payload.ids = photos
        .filter((p) => matched.has(p.id))
        .flatMap((p) => p.sites || [])
        .filter((id) => !previous || previous.has(id));
    }
    return payload;
  }, [
    area,
    status,
    interest,
    verified,
    visual,
    highlighted,
    photos,
    scope,
    amenity,
    limit,
  ]);
  const byId = useMemo(
    () => new Map<string, any>(sites.map((s) => [s.id, s])),
    [sites],
  );
  const counts = useMemo(() => {
    const values = new Map<string, number>();
    for (const p of photos)
      for (const k of p.sites || []) values.set(k, (values.get(k) || 0) + 1);
    return values;
  }, [photos]);

  const site = sites.find((s) => s.id === key),
    file = photos.find((p) => p.id === photo),
    subject = file || site,
    g = subject?.geo;
  const kind = file ? "photo" : "site";
  const visible =
    ids == null ? sites : ids.map((id) => byId.get(id)).filter(Boolean);
  const queueItems = photos.filter(
    (p) =>
      queue === "All" ||
      (queue === "Unassigned"
        ? !p.sites?.length
        : queue === "Verified"
          ? Object.values<any>(p.geo?.links || {}).some((v) => v.verified)
          : queue === "Conflicts"
            ? p.geo?.issues?.length || p.sites?.length > 1
            : Object.values<any>(p.geo?.links || {}).some(
                (l) => l.status === queue,
              )),
  );
  const selectedPhotos = photos.filter((p) => p.sites?.includes(key));
  function reset() {
    controller.current?.abort();
    preview(null);
    accept(false);
    reason("");
    tell("");
    move(null);
    tool("");
    points([]);
    past([]);
    future([]);
    stats(null);
    watermark(false);
    found([]);
    text("");
    cluster([]);
  }
  function show(t) {
    reset();
    fold(false);
    page(t);
    if (t !== "Photos") pic("");
    if (t !== "Visit") plan(null);
  }
  function focus(s) {
    if (!s) return;
    show("Parcel");
    pick(s.id);
    if (s.id !== key) places([]);
    link(s.id);
    const pts = edges(s).map((p) =>
      Array.isArray(p) ? { lat: p[0], lon: p[1] } : fix(p),
    );
    if (position(s)) pts.push(position(s));
    flight(map.current, pts, 20);
  }
  function inspect(p) {
    show("Photos");
    pic(p?.id || "");
    link(p?.sites?.[0] || key || "");
    layer((l) => ({ ...l, Photos: true }));
    if (position(p)) flight(map.current, [position(p)], 16);
  }
  async function run(work) {
    try {
      tell("");
      await work();
    } catch (e) {
      if (e.name !== "AbortError") tell(e.message || "Request unavailable");
    }
  }
  function startRequest() {
    controller.current?.abort();
    controller.current = new AbortController();
    return controller.current.signal;
  }
  useEffect(() => {
    const m = map.current;
    function update() {
      change((n) => n + 1);
    }
    m.on("moveend resize zoomend", update);
    return () => {
      m.off("moveend resize zoomend", update);
      controller.current?.abort();
    };
  }, []);
  useEffect(() => {
    reset();
    fold(false);
    const f = req.filters || {};
    const constraints = f.conditions || req.conditions || [];
    const selectedCircle = constraints.find(
      (c) => c.point && c.radius && !c.away,
    );
    const single = constraints.find((c) => c.category && c.radius && !c.away);
    const additional = constraints.filter(
      (c) => c !== selectedCircle && c !== single,
    );
    const rest: any = {};
    for (const k of ["client", "exclude", "excludeSold", "ids"])
      if (k in f) rest[k] = f[k];
    if (additional.length) rest.conditions = additional;
    setScope(rest);
    state(f.status || "");
    stage(f.interest || "");
    min(f.minArea || 0);
    only(!!f.verified);
    within(false);
    category(single?.category || "");
    radius(single?.radius || selectedCircle?.radius || 2000);
    drawn(
      f.region
        ? { region: f.region }
        : selectedCircle
          ? { circle: selectedCircle }
          : null,
    );
    places(req.places || []);
    filter(req.ids ?? null);
    rows(req.results || []);
    plan(req.route);
    if (req.kind === "photo") inspect(photos.find((p) => p.id === req.id));
    else if (req.kind === "site") focus(sites.find((s) => s.id === req.id));
    else if (req.ids) {
      const pts = req.ids
        .map((id) => position(sites.find((s) => s.id === id)))
        .filter(Boolean);
      pick(req.ids[0] || "");
      pic("");
      page(req.route ? "Visit" : "Explore");
      if (req.route) choose(req.ids);

      flight(map.current, req.route?.stops || [...pts, ...(req.places || [])]);
    } else if (!key) pick(sites[0]?.id || "");
  }, [req]);
  useEffect(() => {
    const p = position(site);
    if (!p) {
      places([]);
      return;
    }
    const c = new AbortController();
    api("geo/nearby", p, c.signal)
      .then((r) => {
        cats(r.categories);
        if (tab === "Parcel") places(r.places);
      })
      .catch(() => {});
    return () => c.abort();
  }, [site, tab]);
  useEffect(() => {
    revisions([]);
    if (!subject) return;
    const c = new AbortController();
    api(
      "geo/history?kind=" + kind + "&id=" + encodeURIComponent(subject.id),
      undefined,
      c.signal,
    )
      .then(revisions)
      .catch(() => {});
    return () => c.abort();
  }, [subject, kind]);
  useEffect(() => {
    geo.context.current = {
      current,
      selection: chosen,
      selected: tab === "Parcel" ? key : undefined,
      viewport: bounds(map.current.getBounds()),
      filters: input,
      results: ids,
      ...(region?.circle
        ? { circle: region.circle }
        : region?.region
          ? { region: region.region }
          : {}),
    };
    return () => {
      geo.context.current = {};
    };
  }, [current, chosen, key, tab, region, extent, input, ids]);
  useEffect(() => {
    setRegionSize(undefined);
    if (!region) return;
    const c = new AbortController();
    api(
      "geo/measure",
      region.circle ? { circle: region.circle } : { boundary: region.region },
      c.signal,
    )
      .then(setRegionSize)
      .catch((e) => {
        if (e.name !== "AbortError") tell(e.message);
      });
    return () => c.abort();
  }, [region]);
  function editArea() {
    if (region.circle) {
      if (!regionSize?.edge) return;
      begin("circle");
      points([region.circle.point, region.edge || regionSize.edge]);
    } else {
      const v = region.region.coordinates[0]
        .slice(0, -1)
        .map(([lon, lat]) => ({ lat, lon }));
      begin(region.shape === "rectangle" ? "rectangle" : "polygon");
      points(region.shape === "rectangle" ? [v[0], v[2]] : v);
    }
  }
  function apply(p: Fix[]) {
    past((old) => [...old, path]);
    future([]);
    points(p);
    stats(null);
    preview(null);
  }
  function begin(t) {
    reset();
    tool(t);
    fold(false);
    if (t === "pin") move(position(subject));
    if (t === "edit")
      points(
        g.boundary.coordinates[0]
          .slice(0, -1)
          .map(([lon, lat]) => ({ lat, lon })),
      );
  }
  function boundary() {
    if (mode === "rectangle" && path.length === 2)
      return bounds(L.latLngBounds(path.map(ll)));
    if (path.length < 3) throw Error("Add at least three corners.");
    return polygon(path);
  }
  useEffect(() => {
    stats(null);
    if (path.length < 2) return;
    const c = new AbortController();
    const timer = setTimeout(
      () =>
        run(async () => {
          const payload =
            mode === "line" ||
            mode === "circle" ||
            (path.length < 3 && mode !== "rectangle")
              ? { points: path, shape: mode }
              : { boundary: boundary() };
          const r = await api("geo/measure", payload, c.signal);
          stats(r);
          tell("");
        }),
      120,
    );
    return () => {
      clearTimeout(timer);
      c.abort();
    };
  }, [path, mode]);
  function applyPin(pt) {
    move(pt);
    preview(null);
    accept(false);
  }
  useEffect(() => {
    const m = map.current,
      group = L.layerGroup().addTo(m),
      zoom = m.getZoom(),
      screen = m.getBounds().pad(0.2);
    const result = ids ? new Set(ids) : null;
    const add = (v) => v.addTo(group);
    const tooltip = (t) => {
      const el = document.createElement("span");
      el.textContent = t;
      return el;
    };
    function dot(p, color, label, r = 7) {
      return add(
        L.circleMarker(ll(p), {
          radius: r,
          weight: 2,
          color: "white",
          fillOpacity: 1,
          fillColor: color,
          interactive: !mode,
        }),
      ).bindTooltip(tooltip(label));
    }
    const cells = new Map<string, any[]>();
    function collect(p, t, item) {
      if (!p || !screen.contains(ll(p))) return;
      const pt = m.latLngToContainerPoint(ll(p)),
        size = zoom >= 18 ? 18 : 46;
      const bucket =
        t + Math.floor(pt.x / size) + "," + Math.floor(pt.y / size);
      if (!cells.has(bucket)) cells.set(bucket, []);
      cells.get(bucket).push({ p, t, item });
    }
    for (const s of sites) {
      const p = s.geo?.marker || position(s),
        active = (s.id === key && tab === "Parcel") || chosen.includes(s.id),
        hit = !result || result.has(s.id);
      if (!p) continue;
      const color = active ? "#12dfb6" : colors[s.status];
      if (
        layers.Parcels &&
        s.geo?.boundary &&
        (zoom >= 14 || active) &&
        (active ||
          screen.contains(ll(p)) ||
          L.latLngBounds(edges(s)).intersects(screen))
      ) {
        const shape = add(
          L.polygon(outline(s), {
            smoothFactor: 0,
            color: active ? "#00ffe0" : hit ? "#f4fffe" : "#96a5ae",
            fillColor: color,
            weight: active ? 4 : 2,
            fillOpacity: hit ? 0.37 : 0.07,
            interactive: !mode,
          }),
        );
        shape
          .bindTooltip(
            tooltip(s.id + " · " + s.status + " · " + s.geo.m2 + " m²"),
          )
          .on("click", () => focus(s));
      }
      if (layers.Labels && (active || hit)) collect(p, "P", s);
      if (
        position(s) &&
        m.distance(ll(p), ll(position(s))) > 2 &&
        (active || (hit && s.geo.revision > 0))
      ) {
        dot(position(s), "#f37549", "Recorded pin · " + s.id).on("click", () =>
          focus(s),
        );
        add(
          L.polyline([ll(position(s)), ll(p)], {
            dashArray: "4 6",
            interactive: false,
          }),
        );
      }
    }
    for (const f of photos) {
      const display = position(f);
      const fixes = [f.geo?.capture, f.geo?.device].filter(Boolean);
      const shared =
        layers.Camera &&
        fixes.some((p) => p.lat === display?.lat && p.lon === display?.lon);
      if (layers.Photos && display && !shared) {
        collect(display, "F", f);
        if (layers.Accuracy && display.accuracyM)
          add(
            L.circle(ll(display), {
              radius: display.accuracyM,
              interactive: false,
            }),
          );
      }
      if (layers.Camera)
        for (const p of fixes) {
          dot(p, "#377cee", p.source, 6).on("click", () => inspect(f));
          if (layers.Accuracy && p.accuracyM)
            add(L.circle(ll(p), { radius: p.accuracyM, interactive: false }));
        }
    }
    for (const list of cells.values()) {
      const { p, t, item } = list[0],
        many = list.length > 1,
        isPhoto = t === "F",
        marked = list.some((o) =>
          isPhoto
            ? o.item.id === photo || highlighted.includes(o.item.id)
            : chosen.includes(o.item.id) ||
              (o.item.id === key && tab === "Parcel"),
        );
      const color = isPhoto
        ? p.verified
          ? "#007a67"
          : "#1855a3"
        : colors[item.status];
      const nPhotos = list.reduce(
        (sum, o) => sum + (counts.get(o.item.id) || 0),
        0,
      );
      const badge =
        !many && !isPhoto && nPhotos
          ? '<span class="geoCount">' + nPhotos + "</span>"
          : "";
      const icon = L.divIcon({
        className:
          "geoDot" +
          (marked ? " selected" : "") +
          (isPhoto && !p.verified ? " estimated" : "") +
          (isPhoto && p.verified ? " attested" : ""),
        iconSize: [32, 32],
        html:
          '<b style="background:' +
          color +
          '">' +
          (many
            ? list.length
            : isPhoto
              ? "◉"
              : String(item.number || "•")
                  .replace(/[^a-z0-9/-]/gi, "")
                  .slice(0, 4)) +
          "</b>" +
          badge,
      });
      add(
        L.marker(ll(p), {
          icon,
          interactive: !mode,
          keyboard: !mode,
          zIndexOffset: marked ? 1000 : 0,
        }),
      )
        .bindTooltip(
          tooltip(
            many
              ? list.length + (isPhoto ? " photo points" : " sites")
              : isPhoto
                ? p.source
                : item.id +
                  " · " +
                  item.status +
                  " · " +
                  nPhotos +
                  " linked photos",
          ),
        )
        .on("click", () => {
          if (!many) {
            if (isPhoto) inspect(item);
            else if (tab === "Visit") toggle(item.id);
            else focus(item);
            return;
          }
          if (
            list.every((o) => o.p.lat === p.lat && o.p.lon === p.lon) ||
            zoom >= 19
          ) {
            cluster(list);
            fold(false);
          } else
            flight(
              m,
              list.map((o) => o.p),
              20,
            );
        });
    }
    if (current && layers.Device) {
      dot(current, "#1062f4", "My location");
      add(
        L.circle(ll(current), { radius: current.accuracy, interactive: false }),
      );
    }
    const style = {
      color: "#006f69",
      weight: 3,
      fillOpacity: 0.12,
      interactive: false,
      dashArray: "6 4",
    };
    if (region?.region && !["circle", "rectangle", "polygon"].includes(mode))
      add(L.geoJSON(region.region, { style }));
    if (region?.circle && !["circle", "rectangle", "polygon"].includes(mode))
      add(
        L.circle(ll(region.circle.point), {
          ...style,
          radius: region.circle.radius,
        }),
      );
    for (const r of layers.Amenities ? near : [])
      dot(r, "#804cac", r.name + " · " + lengthText(r.metres), 6);
    if (route && layers.Route) {
      add(
        L.polyline((route.road?.path || route.stops).map(ll), {
          color: "#087776",
          weight: 5,
          dashArray: route.road ? null : "9 6",
        }),
      );
      route.stops.forEach((p, i) =>
        dot(p, "#073f51", p.id || "Stop").bindTooltip("" + (i + 1), {
          permanent: true,
          direction: "top",
        }),
      );
    }
    if (review?.data.proposed.boundary)
      add(L.geoJSON(review.data.proposed.boundary, { style }));
    if (
      Number.isFinite(pin?.lat) &&
      Number.isFinite(pin?.lon) &&
      Math.abs(pin.lat) <= 90 &&
      Math.abs(pin.lon) <= 180 &&
      mode === "pin"
    ) {
      add(
        L.marker(ll(pin), {
          draggable: !review,
          icon: L.divIcon({ className: "geoProposed", iconSize: [24, 24] }),
        }),
      ).on("dragend", (e) => applyPin(fix(e.target.getLatLng())));
      if (position(subject))
        add(L.polyline([ll(position(subject)), ll(pin)], style));
    }
    if (path.length) {
      if (mode === "circle" && path.length === 2)
        add(
          L.circle(ll(path[0]), {
            ...style,
            radius: m.distance(...path.map(ll)),
          }),
        );
      else if (mode === "rectangle" && path.length === 2)
        add(L.rectangle(L.latLngBounds(path.map(ll)), style));
      else
        add(L.polyline((mode === "line" ? path : closed(path)).map(ll), style));
      path.forEach((p, i) =>
        add(
          L.marker(ll(p), {
            draggable: !review,
            icon: L.divIcon({ className: "geoVertex", iconSize: [17, 17] }),
          }),
        )
          .on("dragend", (e) =>
            apply(
              path.map((v, j) => (j === i ? fix(e.target.getLatLng()) : v)),
            ),
          )
          .on("contextmenu", () => {
            if (!review) apply(path.filter((_, j) => i !== j));
          }),
      );
    }
    function click(e) {
      if (review || !mode) return;
      if (mode === "pin") applyPin(fix(e.latlng));
      else if (["circle", "rectangle"].includes(mode) && path.length >= 2)
        apply([fix(e.latlng)]);
      else apply([...path, fix(e.latlng)]);
    }
    m.on("click", click);
    return () => {
      m.off("click", click);
      group.remove();
    };
  }, [
    extent,
    sites,
    photos,
    layers,
    ids,
    chosen,
    tab,
    key,
    photo,
    mode,
    path,
    pin,
    review,
    current,
    region,
    route,
    near,
    highlighted,
  ]);

  function toggle(id) {
    choose((list) =>
      list.includes(id) ? list.filter((k) => k !== id) : [...list, id],
    );
    plan(null);
  }
  function locateMe() {
    run(async () => {
      const p = await locate();
      gps(p);
      flight(map.current, [p]);
      tell("One-time GPS ±" + lengthText(p.accuracy));
    });
  }
  function runSearch(areaFilter = region) {
    run(async () => {
      const payload = {
        ...input,
        region: areaFilter?.region,
        conditions: [
          ...input.conditions,
          ...(areaFilter?.circle ? [areaFilter.circle] : []),
        ],
      };
      const r = await api("geo/search", payload, startRequest());
      filter(r.results.map((s) => s.id));
      rows(r.results);
      drawn(areaFilter);
      tool("");
      points([]);
      stats(null);
      if (!r.results.length)
        tell("No matching local records. Coverage may be incomplete.");
      else if (!areaFilter)
        flight(
          map.current,
          r.results.map((r) => position(sites.find((s) => s.id === r.id))),
        );
    });
  }
  function proposal(action, extra = {}) {
    run(async () => {
      const payload = {
        kind,
        id: subject.id,
        revision: g.revision,
        action,
        ...extra,
      };
      const data = await api("geo/review", payload, startRequest());
      preview({ payload, data });
      accept(false);
    });
  }
  function submit() {
    run(async () => {
      await api("geo/review", { ...review.payload, note, confirm: true, ack });
      reset();
      await geo.refresh();
      tell("Revision saved · original evidence retained");
    });
  }
  function routing(optimize) {
    run(async () => {
      if (start && !current) throw Error("Use My location first.");
      if (
        road &&
        !confirm(
          "Send these stop coordinates to the configured routing server?",
        )
      )
        return;
      const trip = await api(
        "geo/route",
        {
          ids: chosen,
          optimize,
          start: start ? current : null,
          keepEnd: end,
          mode: road,
        },
        startRequest(),
      );
      plan(trip);
      choose(trip.stops.map((p) => p.id).filter(Boolean));
      flight(map.current, trip.road?.path || trip.stops);
    });
  }
  function openRoute() {
    const pts = route.stops.map((p) => p.lat + "," + p.lon);
    if (pts.length > 5) {
      tell("Use up to five stops for mobile navigation.");
      return;
    }
    if (confirm("Share the selected stop coordinates with Google Maps?")) {
      const params = new URLSearchParams({
        api: "1",
        origin: pts[0],
        destination: pts.at(-1),
        travelmode: road || "driving",
      });
      if (pts.length > 2) params.set("waypoints", pts.slice(1, -1).join("|"));
      window.open(
        "https://www.google.com/maps/dir/?" + params,
        "_blank",
        "noopener,noreferrer",
      );
    }
  }
  function lookup() {
    run(async () => {
      const list = await api("geo/lookup", { text: search }, startRequest());
      found(list);
      if (!list.length)
        tell("No matching local address. Online geocoding is off.");
    });
  }
  const address = (
    <>
      <div className="geoRow">
        <input
          placeholder="Address, layout or landmark"
          value={search}
          onChange={(e) => text(e.target.value)}
        />
        <button aria-label="Look up address" onClick={lookup}>
          <Search size={16} />
        </button>
      </div>
      {results.map((r, i) => (
        <button
          className="geoItem"
          key={i}
          onClick={() => {
            if (mode === "pin") applyPin(r);
            else drawn({ circle: { point: r, radius: limit } });
            flight(map.current, [r]);
            found([]);
          }}
        >
          {r.name}
          <small>
            {coords(r)} · {r.source}
          </small>
        </button>
      ))}
    </>
  );
  const optionList = sites.map((s) => (
    <option value={s.id} key={s.id}>
      {s.id} · {s.name}
    </option>
  ));
  const source = (
    <div className="geoStats">
      <b>{position(subject)?.source || "Unknown position"}</b>
      <small>
        {coords(position(subject))} ·{" "}
        {position(subject)?.verified ? "Verified" : "Unverified"}
      </small>
      {position(subject)?.verified && (
        <small>
          {position(subject).authority} · {position(subject).method} ·{" "}
          {position(subject).verifiedAt}
        </small>
      )}
      {g?.capture && <small>Camera GPS · {coords(g.capture)}</small>}
      {g?.device && (
        <small>
          {g.locationMode === "upload" ? "Device at upload" : "Device"} · {coords(g.device)}
          {g.device.accuracyM != null && <> · ±{lengthText(g.device.accuracyM)}</>}
          {g.device.observedAt && <> · {new Date(g.device.observedAt).toLocaleString()}</>}
        </small>
      )}
      {g?.listing && <small>Original estimate · {coords(g.listing)}</small>}
      {g?.issues?.map((x) => (
        <small className="geoWarn" key={x}>
          {x}
        </small>
      ))}
    </div>
  );
  const timeline = history.length > 0 && (
    <details>
      <summary>Revision history · {g?.revision}</summary>
      {history.map((h) => (
        <div className="geoStats" key={h.revision}>
          <b>
            v{h.revision} · {h.action}
          </b>
          <small>
            {new Date(h.at).toLocaleString()} · {h.note}
          </small>
          <button
            onClick={() => proposal("restore", { target: h.revision - 1 })}
          >
            Restore v{h.revision - 1}
          </button>
        </div>
      ))}
    </details>
  );
  const data = review?.data;
  const metric = table.find((r) => r.id === key);
  return (
    <section
      className={"geoPanel" + (small ? " folded" : "")}
      aria-label="Geospatial tools"
    >
      <div className="geoHead">
        <MapPinned size={20} />
        <strong>Map tools</strong>
        <button title="My location" onClick={locateMe}>
          <LocateFixed size={18} />
        </button>
        <button title="Collapse tools" onClick={() => fold(!small)}>
          <ChevronDown size={17} />
        </button>
        <button title="Close tools" onClick={() => geo.show(null)}>
          <X size={18} />
        </button>
      </div>
      {!small && (
        <>
          <div className="geoTabs">
            {["Explore", "Parcel", "Photos", "Visit"].map((t) => (
              <button
                key={t}
                className={tab === t ? "on" : ""}
                onClick={() => show(t)}
              >
                {t}
              </button>
            ))}
          </div>
          <div className="geoBody" key={tab + mode + !!review + photo}>
            {msg && (
              <div role="status" className="geoNotice">
                {msg}
              </div>
            )}
            {batch.length > 0 && (
              <div>
                <b>Choose a point · {batch.length}</b>
                {batch.map(({ item, t }) => (
                  <button
                    className="geoItem"
                    key={item.id}
                    onClick={() => (t === "P" ? focus(item) : inspect(item))}
                  >
                    {t === "P" ? item.id : item.file || item.site}
                  </button>
                ))}
              </div>
            )}
            {review ? (
              <>
                <h3>Review {review.payload.action}</h3>
                <div className="geoStats">
                  <small>
                    Before · {coords(data.old)} · {data.old?.source}
                  </small>
                  <small>
                    Proposed · {coords(data.new)} · {data.new?.source}
                  </small>
                  <b>{lengthText(data.moved)} moved</b>
                  <small>
                    Existing {file ? "property links" : "linked photos"} ·{" "}
                    {file
                      ? data.linked.join(", ") || "None"
                      : data.linked.length}
                  </small>
                  <small>Unverified · No other pins or CRM statuses move</small>
                  {review.payload.site && (
                    <b>
                      {review.payload.site} · {review.payload.status}
                    </b>
                  )}
                  {review.payload.action === "restore" && (
                    <b>Restore entire record v{review.payload.target}</b>
                  )}
                </div>
                <Measurements g={data.proposed} />
                <input
                  placeholder="Evidence and review notes"
                  value={note}
                  maxLength={500}
                  onChange={(e) => reason(e.target.value)}
                />
                {data.warnings.map((w) => (
                  <small className="geoWarn" key={w}>
                    {w}
                  </small>
                ))}
                {!!data.warnings.length && (
                  <label>
                    <input
                      type="checkbox"
                      checked={ack}
                      onChange={(e) => accept(e.target.checked)}
                    />
                    I reviewed all warnings
                  </label>
                )}
                <div className="geoRow">
                  <button
                    className="on"
                    disabled={data.warnings.length > 0 && !ack}
                    onClick={submit}
                  >
                    Confirm revision
                  </button>
                  <button onClick={reset}>Cancel</button>
                </div>
              </>
            ) : mode ? (
              <>
                <h3>{mode === "pin" ? "Correct location" : title(mode)}</h3>
                {mode === "pin" ? (
                  <>
                    {source}
                    <small>
                      Click the map, drag the proposed pin or enter coordinates.
                    </small>
                    <div className="geoRow">
                      {["lat", "lon"].map((k) => (
                        <input
                          key={k}
                          type="number"
                          step="any"
                          aria-label={k}
                          value={pin?.[k] ?? ""}
                          onChange={(e) =>
                            applyPin({
                              ...pin,
                              [k]:
                                e.target.value === ""
                                  ? undefined
                                  : +e.target.value,
                            })
                          }
                        />
                      ))}
                    </div>
                    {address}
                    <button
                      className="on"
                      onClick={() =>
                        proposal("pin", { lat: pin?.lat, lon: pin?.lon })
                      }
                    >
                      Review move
                    </button>
                  </>
                ) : (
                  <>
                    <small>
                      {["rectangle", "circle"].includes(mode)
                        ? "Choose two points."
                        : "Click to append points. Drag vertices or right-click to remove."}{" "}
                      · {path.length} points
                    </small>
                    <div className="geoRow">
                      <button
                        disabled={!back.length}
                        onClick={() => {
                          future([...next, path]);
                          points(back.at(-1));
                          past(back.slice(0, -1));
                        }}
                      >
                        <Undo2 size={14} />
                        Undo
                      </button>
                      <button
                        disabled={!next.length}
                        onClick={() => {
                          past([...back, path]);
                          points(next.at(-1));
                          future(next.slice(0, -1));
                        }}
                      >
                        <Redo2 size={14} />
                        Redo
                      </button>
                      <button
                        disabled={!path.length}
                        onClick={() => apply(path.slice(0, -1))}
                      >
                        Remove last
                      </button>
                      <button disabled={!path.length} onClick={() => apply([])}>
                        Reset
                      </button>
                    </div>
                    <Measurements g={measure} />
                    {mode !== "line" && (
                      <button
                        className="on"
                        disabled={
                          !measure ||
                          path.length <
                            (["rectangle", "circle"].includes(mode) ? 2 : 3)
                        }
                        onClick={() => {
                          if (["draw", "edit"].includes(mode))
                            proposal("boundary", { boundary: boundary() });
                          else
                            runSearch(
                              mode === "circle"
                                ? {
                                    edge: path[1],
                                    circle: {
                                      point: path[0],
                                      radius: measure.metres,
                                    },
                                  }
                                : { region: boundary(), shape: mode },
                            );
                        }}
                      >
                        {["draw", "edit"].includes(mode)
                          ? "Review boundary"
                          : "Search shape"}
                      </button>
                    )}
                  </>
                )}
                <button onClick={reset}>Cancel</button>
              </>
            ) : (
              <>
                <details>
                  <summary>Layers &amp; accuracy</summary>
                  <div className="geoRow">
                    {Object.entries(layers).map(([k, v]) => (
                      <label key={k}>
                        <input
                          type="checkbox"
                          checked={v}
                          onChange={() => layer({ ...layers, [k]: !v })}
                        />
                        {k}
                      </label>
                    ))}
                  </div>
                  <small>
                    Dashed blue · photo display point. Solid blue · camera or
                    device. Orange · separate property pin. Purple · amenity.
                    Accuracy rings appear only for reported radii.
                  </small>
                  {current && (
                    <button onClick={() => gps(null)}>
                      Forget my location
                    </button>
                  )}
                </details>
                {tab === "Explore" && (
                  <>
                    <div className="geoRow">
                      <button
                        className="on"
                        onClick={() =>
                          runSearch({
                            region: bounds(map.current.getBounds()),
                            shape: "rectangle",
                          })
                        }
                      >
                        <Crosshair size={15} />
                        Search this area
                      </button>
                      <button
                        onClick={() => {
                          controller.current?.abort();
                          setScope({});
                          drawn(null);
                          filter(null);
                          rows([]);
                          state("");
                          stage("");
                          category("");
                          only(false);
                          min(0);
                          within(false);
                          tell("");
                        }}
                      >
                        Clear
                      </button>
                    </div>
                    <div className="geoRow">
                      {["rectangle", "circle", "polygon", "line"].map((k) => (
                        <button key={k} onClick={() => begin(k)}>
                          {k === "line" ? "Measure" : k}
                        </button>
                      ))}
                    </div>
                    <div className="geoRow">
                      <select
                        aria-label="Availability"
                        value={status}
                        onChange={(e) => state(e.target.value)}
                      >
                        <option value="">All statuses</option>
                        {Object.keys(colors).map((k) => (
                          <option key={k}>{k}</option>
                        ))}
                      </select>
                      <select
                        aria-label="Interest"
                        value={interest}
                        onChange={(e) => stage(e.target.value)}
                      >
                        <option value="">Any interest</option>
                        {[
                          "Confirmed",
                          "Continue meeting",
                          "Enquiry",
                          "Rejected",
                        ].map((k) => (
                          <option key={k}>{k}</option>
                        ))}
                      </select>
                    </div>
                    <div className="geoRow">
                      <select
                        aria-label="Amenity"
                        value={amenity}
                        onChange={(e) => category(e.target.value)}
                      >
                        <option value="">Any amenity</option>
                        {categories.map((k) => (
                          <option key={k} value={k}>
                            {title(k)}
                          </option>
                        ))}
                      </select>
                      <label>
                        Radius m
                        <input
                          aria-label="Radius m"
                          type="number"
                          min="1"
                          value={limit}
                          onChange={(e) => radius(+e.target.value)}
                        />
                      </label>
                    </div>
                    <details>
                      <summary>Point search &amp; more filters</summary>
                      {address}
                      {current && (
                        <button
                          onClick={() =>
                            drawn({ circle: { point: current, radius: limit } })
                          }
                        >
                          Around me
                        </button>
                      )}
                      <label>
                        Min m²
                        <input
                          type="number"
                          min={0}
                          value={area}
                          onChange={(e) => min(+e.target.value)}
                        />
                      </label>
                      <label>
                        <input
                          type="checkbox"
                          checked={verified}
                          onChange={() => only(!verified)}
                        />
                        Independently verified only
                      </label>
                      <label>
                        <input
                          type="checkbox"
                          checked={visual}
                          onChange={() => within(!visual)}
                        />
                        Confirmed links to visual results
                      </label>
                    </details>
                    <button className="on" onClick={() => runSearch()}>
                      Apply filters
                    </button>
                    {Object.keys(scope).length > 0 && (
                      <small>
                        Assistant filters retained · Clear to start over
                      </small>
                    )}
                    {region && (
                      <>
                        <small>
                          Selected{" "}
                          {region.circle
                            ? "circle · " + lengthText(region.circle.radius)
                            : "map region"}{" "}
                          · property pins inside
                        </small>
                        {regionSize && (
                          <small>
                            {regionSize.m2.toLocaleString(undefined, {
                              maximumFractionDigits: 1,
                            })}{" "}
                            m² ·{" "}
                            {regionSize.ft2.toLocaleString(undefined, {
                              maximumFractionDigits: 1,
                            })}{" "}
                            ft² · estimated
                          </small>
                        )}
                        <div className="geoRow">
                          <button
                            disabled={!!region.circle && !regionSize}
                            onClick={editArea}
                          >
                            Edit area
                          </button>
                          <button onClick={() => runSearch(null)}>
                            Remove area
                          </button>
                        </div>
                      </>
                    )}
                    <b>{visible.length} {visible.length===1?"property":"properties"} · recorded pins</b>
                    {attribution}
                    {visible.slice(0, 100).map((s, i) => (
                      <div className="geoRow" key={s.id}>
                        <button className="geoItem" onClick={() => focus(s)}>
                          <b>
                            {s.id} · {s.status}
                          </b>
                          <small>{s.name}</small>
                          {table[i]?.distances.map((d, j) => (
                            <small key={j}>
                              {d.place.name || "Point"} · {lengthText(d.metres)}{" "}
                              straight-line
                            </small>
                          ))}
                        </button>
                        <button
                          aria-label={"Select " + s.id}
                          className={chosen.includes(s.id) ? "on" : ""}
                          onClick={() => toggle(s.id)}
                        >
                          {chosen.includes(s.id) ? "✓" : "+"}
                        </button>
                      </div>
                    ))}
                    {visible.length > 100 && (
                      <small>
                        First 100 shown. Narrow the search to see more.
                      </small>
                    )}
                  </>
                )}

                {tab === "Parcel" && (
                  <>
                    <select
                      aria-label="Inspect parcel"
                      value={key}
                      onChange={(e) =>
                        focus(sites.find((s) => s.id === e.target.value))
                      }
                    >
                      {optionList}
                    </select>
                    {site && (
                      <>
                        <div className="geoTitle">
                          <strong>
                            {site.id} · #{site.number}
                          </strong>
                          <b>{site.status}</b>
                        </div>
                        <small>
                          {site.name} · {site.record} m² recorded ·{" "}
                          {selectedPhotos.length} photos
                        </small>
                        <small>
                          CRM interest ·{" "}
                          {Object.entries(
                            Object.values<string>(site.interests || {}).reduce(
                              (totals, v) => ({
                                ...totals,
                                [v]: (totals[v] || 0) + 1,
                              }),
                              {},
                            ),
                          )
                            .map(([name, value]) => name + " " + value)
                            .join(" · ") || "None recorded"}
                        </small>
                        <div className="geoRow">
                          <button onClick={() => focus(site)}>Focus</button>
                          <button onClick={() => select(site)}>Details</button>
                          <button onClick={() => toggle(key)}>
                            {chosen.includes(key) ? "Remove stop" : "Add stop"}
                          </button>
                        </div>
                        {source}
                        <div className="geoRow">
                          <button className="on" onClick={() => begin("pin")}>
                            Correct location
                          </button>
                          <button onClick={() => begin("line")}>Measure</button>
                        </div>
                        {current && position(site) && (
                          <small>
                            From device ≈{" "}
                            {lengthText(
                              map.current.distance(
                                ll(current),
                                ll(position(site)),
                              ),
                            )}{" "}
                            straight-line
                          </small>
                        )}
                        {metric?.distances.map((d, i) => (
                          <small key={i}>
                            {d.place.name} · {lengthText(d.metres)}{" "}
                            straight-line
                          </small>
                        ))}
                        <b>
                          {g?.source} ·{" "}
                          {g?.verified ? "Verified outline" : "Unverified"}
                        </b>
                        <Measurements g={g} />
                        <div className="geoRow">
                          <button onClick={() => begin("draw")}>
                            Draw boundary
                          </button>
                          {g?.boundary?.type === "Polygon" &&
                            g.boundary.coordinates.length === 1 && (
                              <button onClick={() => begin("edit")}>
                                Edit vertices
                              </button>
                            )}
                          <label className="geoFile">
                            Import GeoJSON
                            <input
                              type="file"
                              hidden
                              accept=".geojson,.json"
                              onChange={(e) => {
                                const f = e.target.files[0];
                                run(async () => {
                                  if (!f || f.size > 1000000)
                                    throw Error(
                                      "Use one GeoJSON geometry under 1 MB",
                                    );
                                  const obj = JSON.parse(await f.text());
                                  if (obj.crs)
                                    throw Error(
                                      "Convert to WGS84 before import",
                                    );
                                  proposal("boundary", {
                                    boundary: obj.geometry || obj,
                                    imported: true,
                                  });
                                });
                              }}
                            />
                          </label>
                        </div>
                        {timeline}
                        {selectedPhotos.map((p) => (
                          <button key={p.id} onClick={() => inspect(p)}>
                            <img width={42} src={media(p)} />
                            {p.file || "Linked photo"}
                          </button>
                        ))}
                        <h3>Nearby · straight-line</h3>
                        {attribution}
                        {!near.length && (
                          <small>No local coverage loaded.</small>
                        )}
                        {near.map((r) => (
                          <button
                            className="geoItem"
                            key={r.category}
                            onClick={() =>
                              flight(map.current, [position(site), r])
                            }
                          >
                            <b>
                              {title(r.category)} · {lengthText(r.metres)}
                            </b>
                            <small>
                              {r.name} · {r.method} ·{" "}
                              {r.timestamp?.slice(0, 10)}
                            </small>
                          </button>
                        ))}
                      </>
                    )}
                  </>
                )}
                {tab === "Photos" && (
                  <>
                    <div className="geoRow">
                      <select
                        aria-label="Photo review queue"
                        value={queue}
                        onChange={(e) => {
                          group(e.target.value);
                          pic("");
                          watermark(false);
                        }}
                      >
                        {[
                          "All",
                          "Unassigned",
                          "suggested",
                          "confirmed",
                          "rejected",
                          "Conflicts",
                          "Verified",
                        ].map((k) => (
                          <option key={k}>{k}</option>
                        ))}
                      </select>
                      <select
                        aria-label="Inspect photograph"
                        value={photo}
                        onChange={(e) =>
                          inspect(photos.find((p) => p.id === e.target.value))
                        }
                      >
                        <option value="">{queueItems.length} photos</option>
                        {queueItems.map((p) => (
                          <option key={p.id} value={p.id}>
                            {p.file || p.id.slice(0, 9)}
                          </option>
                        ))}
                      </select>
                    </div>
                    {file ? (
                      <>
                        <img
                          className="geoPhoto"
                          src={
                            stamp
                              ? base +
                                "/api/geo/footer/" +
                                photo +
                                "?v=" +
                                g.revision
                              : media(file)
                          }
                          alt={
                            stamp
                              ? "Location footer preview"
                              : "Original photo thumbnail"
                          }
                        />
                        <div className="geoRow">
                          <button onClick={() => openPhoto(file)}>
                            Open photo
                          </button>
                          <button
                            className="on"
                            onClick={() => watermark(!stamp)}
                          >
                            {stamp ? "Thumbnail" : "Preview footer"}
                          </button>
                        </div>
                        <b>{file.address}</b>
                        {source}
                        <button onClick={() => begin("pin")}>
                          Correct location
                        </button>
                        <h3>Parcel links · {file.sites.length} confirmed</h3>
                        <small>
                          Camera position alone does not identify the subject.
                          Confirm only with evidence.
                        </small>
                        {Object.entries<any>(g.links).map(([k, v]) => (
                          <button key={k} onClick={() => link(k)}>
                            {k} · {v.verified ? "Verified" : v.status} ·{" "}
                            {v.source}
                          </button>
                        ))}
                        <select
                          aria-label="Link parcel"
                          value={target}
                          onChange={(e) => link(e.target.value)}
                        >
                          <option value="">Choose a parcel</option>
                          {optionList}
                        </select>
                        <div className="geoRow">
                          {["suggested", "confirmed", "rejected"].map(
                            (status, i) => (
                              <button
                                key={status}
                                disabled={!target}
                                onClick={() =>
                                  proposal("link", { site: target, status })
                                }
                              >
                                {["Suggest", "Confirm link", "Reject"][i]}
                              </button>
                            ),
                          )}
                        </div>
                        {timeline}
                      </>
                    ) : (
                      <div className="geoGallery">
                        {queueItems.slice(0, 120).map((p) => (
                          <button key={p.id} onClick={() => inspect(p)}>
                            <img alt={p.site} src={media(p)} loading="lazy" />
                          </button>
                        ))}
                      </div>
                    )}
                  </>
                )}
                {tab === "Visit" && (
                  <>
                    <h3>
                      <Route size={16} /> Compare &amp; plan · {chosen.length}{" "}
                      stops
                    </h3>
                    <select
                      aria-label="Add a stop"
                      value=""
                      onChange={(e) => {
                        if (e.target.value && !chosen.includes(e.target.value))
                          toggle(e.target.value);
                      }}
                    >
                      <option value="">Add a property</option>
                      {optionList}
                    </select>
                    <small>
                      Tap markers to add or remove stops. The first stop is the
                      start.
                    </small>
                    {chosen.map((id, i) => (
                      <div key={id} className="geoRow">
                        <b>
                          {i + 1} · {id}
                        </b>
                        <button
                          disabled={!i}
                          onClick={() => {
                            const a = chosen.slice();
                            a.splice(i, 1);
                            a.splice(i - 1, 0, id);
                            choose(a);
                            plan(null);
                          }}
                        >
                          ↑
                        </button>
                        <button
                          aria-label={"Remove " + id}
                          onClick={() => toggle(id)}
                        >
                          ×
                        </button>
                      </div>
                    ))}
                    <label>
                      <input
                        type="checkbox"
                        checked={start}
                        onChange={() => {
                          here(!start);
                          plan(null);
                        }}
                      />
                      Start at my location
                    </label>
                    <label>
                      <input
                        type="checkbox"
                        checked={end}
                        onChange={() => {
                          last(!end);
                          plan(null);
                        }}
                      />
                      Keep last stop fixed
                    </label>
                    <select
                      aria-label="Travel mode"
                      value={road}
                      onChange={(e) => {
                        profile(e.target.value);
                        plan(null);
                      }}
                    >
                      <option value="">Straight-line · offline</option>
                      <option value="driving">
                        Driving · configured server
                      </option>
                      <option value="walking">
                        Walking · configured server
                      </option>
                    </select>
                    <div className="geoRow">
                      <button className="on" onClick={() => routing(false)}>
                        Calculate
                      </button>
                      <button onClick={() => routing(true)}>
                        Suggest order
                      </button>
                    </div>
                    {route && (
                      <>
                        <Measurements g={route} />
                        <small>
                          {route.heuristic
                            ? "Nearest-neighbour heuristic. "
                            : ""}
                          {route.message}
                        </small>
                        {route.road && (
                          <b>
                            {lengthText(route.road.metres)} ·{" "}
                            {Math.round(route.road.seconds / 60)} min estimated
                          </b>
                        )}
                        <button onClick={openRoute}>Open Google Maps ↗</button>
                      </>
                    )}
                  </>
                )}
              </>
            )}
          </div>
        </>
      )}
    </section>
  );
}
