// Dashboard maps. Everything loads from this server: no CDN, no outside tiles (CONSTRAINTS C-4).
import * as maplibregl from "./vendor/maplibre-gl.mjs";

const meta = (name) => document.querySelector(`meta[name="${name}"]`)?.content;
const VENDOR = meta("tracker-static");
const TILES = meta("tracker-tiles");
// Costa Rica centre: a neutral first view before any point arrives.
const START = { center: [-84.1, 9.9], zoom: 7 };
const DARK = document.documentElement.classList.contains("dark");  // ACC-07: set by the server from the cookie
const GROUND = DARK ? "#26272b" : "#f3efe4";
const HOUR_CYCLE = document.documentElement.dataset.clock === "24" ? "h23" : "h12";  // ACC-07.3

function plainStyle() {
  return {
    version: 8,
    // String concat, not new URL(): URL() would encode the {fontstack} and {range} tokens.
    glyphs: `${location.origin}${VENDOR}fonts/{fontstack}/{range}.pbf`,
    sources: {},
    layers: [{ id: "bg", type: "background", paint: { "background-color": GROUND } }],
  };
}

async function baseStyle() {
  // The map file is optional (ADR-008): without it the points show on a plain background.
  if (meta("tracker-has-map") !== "1" || !window.pmtiles || !window.basemaps) {
    const note = document.getElementById("map-note");
    if (note) note.hidden = false;
    return plainStyle();
  }
  const protocol = new window.pmtiles.Protocol();
  maplibregl.addProtocol("pmtiles", protocol.tile);
  const style = plainStyle();
  style.sprite = new URL(`${VENDOR}sprites/light`, location.href).href;
  style.sources.protomaps = {
    type: "vector",
    url: `pmtiles://${new URL(TILES, location.href).href}`,
    attribution: "© OpenStreetMap",
  };
  // The ground matches the paper of the panels: cream on "light", carbon on "dark" (docs/ui-style.md, ACC-07).
  const flavor = { ...window.basemaps.namedFlavor(DARK ? "dark" : "light"), background: GROUND, earth: GROUND };
  style.layers = window.basemaps.layers("protomaps", flavor, { lang: "es" });
  return style;
}

async function makeMap() {
  // Wait for the deferred UMD scripts (pmtiles, basemaps).
  if (document.readyState === "loading") await new Promise((r) => document.addEventListener("DOMContentLoaded", r));
  const map = new maplibregl.Map({ container: "map", style: await baseStyle(), ...START, attributionControl: { compact: true } });
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }));
  await new Promise((r) => map.on("load", r));
  return map;
}

// ---- shapes ----------------------------------------------------------------------------------------------

function circle([lon, lat], radiusM, steps = 48) {
  const ring = [];
  const dLat = radiusM / 111320;
  const dLon = radiusM / (111320 * Math.cos((lat * Math.PI) / 180));
  for (let i = 0; i <= steps; i++) {
    const a = (i / steps) * 2 * Math.PI;
    ring.push([lon + dLon * Math.cos(a), lat + dLat * Math.sin(a)]);
  }
  return ring;
}

function placeFeature(p) {
  const ring = p.polygon ? [...p.polygon.map(([la, lo]) => [lo, la]), [p.polygon[0][1], p.polygon[0][0]]]
    : circle([p.lon, p.lat], p.radius_m || 100);
  return { type: "Feature", properties: { name: p.name, privacy: !!p.privacy }, geometry: { type: "Polygon", coordinates: [ring] } };
}

// Privacy zones (PRV-01) are purple, so nobody takes them for a place that sends alerts.
const PLACE_COLOR = ["case", ["get", "privacy"], "#6b4ba1", "#2f7d5b"];

// LOC-07.4: under this on-screen radius a place turns into a pin of fixed size, so it stays visible from far.
const PIN_BELOW_PX = 12;

function metres(a, b) {  // [lon, lat] pairs; equirectangular, exact enough at place scale
  const r = Math.PI / 180, x = (b[0] - a[0]) * r * Math.cos(((a[1] + b[1]) / 2) * r), y = (b[1] - a[1]) * r;
  return Math.hypot(x, y) * 6371000;
}

function pinImage(color) {
  const r = window.devicePixelRatio || 1;
  const c = Object.assign(document.createElement("canvas"), { width: 22 * r, height: 30 * r });
  const g = c.getContext("2d");
  g.scale(r, r);
  g.beginPath();
  g.arc(11, 11, 9, 0.75 * Math.PI, 0.25 * Math.PI);  // over the top, then down to the tip
  g.lineTo(11, 28);
  g.closePath();
  g.fillStyle = color;
  g.strokeStyle = "#1b1b18";
  g.lineWidth = 2;
  g.fill();
  g.stroke();
  g.beginPath();
  g.arc(11, 11, 3.5, 0, 2 * Math.PI);
  g.fillStyle = "#fff";
  g.fill();
  return { image: g.getImageData(0, 0, c.width, c.height), pixelRatio: r };
}

function addPlaceLayers(map, id) {
  const empty = { type: "FeatureCollection", features: [] };
  const big = ["!=", ["get", "small"], true];
  map.addSource(id, { type: "geojson", data: empty });
  map.addLayer({ id: `${id}-fill`, type: "fill", source: id, filter: big, paint: { "fill-color": PLACE_COLOR, "fill-opacity": 0.12 } });
  map.addLayer({ id: `${id}-line`, type: "line", source: id, filter: big, paint: { "line-color": PLACE_COLOR, "line-width": 2 } });
  for (const [name, color] of [["pin-place", "#2f7d5b"], ["pin-privacy", "#6b4ba1"]]) {
    if (!map.hasImage(name)) { const { image, pixelRatio } = pinImage(color); map.addImage(name, image, { pixelRatio }); }
  }
  map.addSource(`${id}-pins`, { type: "geojson", data: empty });
  map.addLayer({
    id: `${id}-pin`, type: "symbol", source: `${id}-pins`,
    layout: { "icon-image": ["case", ["get", "privacy"], "pin-privacy", "pin-place"], "icon-anchor": "bottom", "icon-allow-overlap": true },
  });
  map.on("zoom", () => map[`places:${id}`]?.());
}

// Shapes when they are big enough to see, pins when they are not (LOC-07.4).
function setPlaces(map, id, places) {
  const items = places.map((p) => {
    const f = placeFeature(p);
    if (!p.polygon) return { f, centre: [p.lon, p.lat], size: p.radius_m || 100 };
    const pts = p.polygon.map(([la, lo]) => [lo, la]);
    const centre = [pts.reduce((s, q) => s + q[0], 0) / pts.length, pts.reduce((s, q) => s + q[1], 0) / pts.length];
    return { f, centre, size: Math.max(...pts.map((q) => metres(centre, q))) };
  });
  let last = null;
  const update = () => {
    const mpp = (lat) => (40075016.686 * Math.cos((lat * Math.PI) / 180)) / (512 * 2 ** map.getZoom());
    const small = items.map((it) => it.size / mpp(it.centre[1]) < PIN_BELOW_PX);
    const key = small.join();
    if (key === last) return;  // nothing crossed the limit: skip the redraw while zooming
    last = key;
    map.getSource(id).setData({
      type: "FeatureCollection",
      features: items.map((it, i) => ({ ...it.f, properties: { ...it.f.properties, small: small[i] } })),
    });
    map.getSource(`${id}-pins`).setData({
      type: "FeatureCollection",
      features: items.filter((_, i) => small[i]).map((it) => ({
        type: "Feature", properties: { privacy: !!it.f.properties.privacy }, geometry: { type: "Point", coordinates: it.centre },
      })),
    });
  };
  map[`places:${id}`] = update;
  update();
}

// The panel covers part of the map (bottom on phones, left on wide screens): fit and center in the rest.
function panelPadding() {
  const aside = document.querySelector("main.split > aside");
  const pad = { top: 60, right: 60, bottom: 60, left: 60 };
  if (!aside) return pad;
  if (window.innerWidth >= 900) pad.left += aside.offsetWidth + 16;
  else pad.bottom += aside.offsetHeight;
  return pad;
}

function fit(map, coords, maxZoom = 15) {
  if (!coords.length) return;
  const b = coords.reduce((acc, c) => acc.extend(c), new maplibregl.LngLatBounds(coords[0], coords[0]));
  map.fitBounds(b, { padding: panelPadding(), maxZoom, duration: 0 });
}

// ---- live map --------------------------------------------------------------------------------------------

// One flat color per person, from the subject ID: stable, and no database field (docs/ui-style.md).
const PERSON_COLORS = ["#ffd23f", "#70d6ff", "#ff8fc7", "#7ae582", "#ffa94d", "#b79cff"];
const colorOf = (id) => PERSON_COLORS[Number(id) % PERSON_COLORS.length];
const STALE_S = 3600;  // older than this, the person shows gray
const SPEED_MAX_AGE_S = 300;  // LOC-02.3: no speed for a point older than 5 min

function ago(s) {
  if (s == null) return "sin datos";
  if (s < 90) return "ahora";
  if (s < 3600) return `hace ${Math.round(s / 60)} min`;
  if (s < 86400) return `hace ${Math.round(s / 3600)} h`;
  return `hace ${Math.round(s / 86400)} d`;
}

function icon(name) {
  return `<svg class="i"><use href="#i-${name}"/></svg>`;
}

function insidePlace(pt, place) {
  if (!place.polygon) return metres([pt.lon, pt.lat], [place.lon, place.lat]) <= (place.radius_m || 100);
  let inside = false;  // ray casting over [lat, lon] corners
  const poly = place.polygon;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [yi, xi] = poly[i], [yj, xj] = poly[j];
    if ((yi > pt.lat) !== (yj > pt.lat) && pt.lon < ((xj - xi) * (pt.lat - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

function speedOf(s) {
  const kmh = s.point?.speed_kmh;
  return kmh >= 1 && s.age_s < SPEED_MAX_AGE_S ? Math.round(kmh) : null;
}

function statusOf(s, places) {
  if (!s.point) return "Sin ubicación todavía";
  const parts = [];
  const place = places.find((p) => !p.privacy && insidePlace(s.point, p));
  const kmh = speedOf(s);
  if (place) parts.push(`En ${place.name}`);
  else if (kmh) parts.push(`${kmh} km/h`);
  parts.push(ago(s.age_s));
  if (s.point.acc != null) parts.push(`±${s.point.acc} m`);
  return parts.join(" · ");
}

function batteryHtml(p) {
  if (p?.battery == null) return "";
  const charging = p.battery_state === "charging";
  return `${icon(charging ? "bolt" : "batt")}${p.battery} %`;
}

async function livePage() {
  const map = await makeMap();
  addPlaceLayers(map, "places");
  const list = document.getElementById("people");
  const tpl = document.getElementById("person-tpl");
  const markers = new Map();
  let fitted = false;
  let openId = null;

  function open(id, fly) {
    openId = openId === id && !fly ? null : id;
    for (const li of list.querySelectorAll(".person")) li.classList.toggle("open", li.dataset.id === String(openId));
    const m = markers.get(id);
    if (fly && m) map.flyTo({ center: m.getLngLat(), zoom: Math.max(map.getZoom(), 15), padding: panelPadding() });
  }

  function marker(s) {
    let m = markers.get(s.id);
    if (!m) {
      const el = document.createElement("div");
      el.className = "marker";
      el.innerHTML = '<span class="avatar"></span><span class="tag"></span>';
      el.addEventListener("click", (e) => {
        e.stopPropagation();
        open(s.id, true);
        list.querySelector(`[data-id="${s.id}"]`)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
      });
      m = new maplibregl.Marker({ element: el, anchor: "center" });
      markers.set(s.id, m);
    }
    const el = m.getElement();
    const kmh = speedOf(s);
    el.classList.toggle("stale", s.age_s > STALE_S);
    const av = el.querySelector(".avatar");
    av.textContent = s.tid;
    av.style.background = colorOf(s.id);
    el.querySelector(".tag").textContent = s.age_s > STALE_S ? `${s.name} · ${ago(s.age_s)}` : kmh ? `${s.name} · ${kmh} km/h` : s.name;
    m.setLngLat([s.point.lon, s.point.lat]).addTo(map);
  }

  function card(s, places) {
    const li = tpl.content.firstElementChild.cloneNode(true);
    li.dataset.id = s.id;
    li.classList.toggle("stale", !s.point || s.age_s > STALE_S);
    li.classList.toggle("open", s.id === openId);
    const av = li.querySelector(".avatar");
    av.textContent = s.tid;
    av.style.background = colorOf(s.id);
    li.querySelector(".name").textContent = s.name;
    li.querySelector(".status").textContent = statusOf(s, places);
    const batt = li.querySelector(".batt");
    batt.innerHTML = batteryHtml(s.point);
    batt.classList.toggle("low", s.point?.battery != null && s.point.battery < 20);
    const links = li.querySelector(".links");
    const link = (href, ic, text) => {
      const a = Object.assign(document.createElement("a"), { href, className: "button", rel: "noreferrer", innerHTML: icon(ic) });
      a.append(text);
      return a;
    };
    if (s.point) {
      const b = Object.assign(document.createElement("button"), { type: "button", className: "primary", innerHTML: `${icon("target")}Centrar` });
      b.onclick = () => open(s.id, true);
      links.append(b);
    }
    if (s.phone) links.append(link(`tel:${s.phone}`, "phone", "Llamar"));
    if (s.whatsapp) links.append(link(`https://wa.me/${s.phone.slice(1)}`, "chat", "WhatsApp"));
    if (s.signal) links.append(link(`sgnl://signal.me/#p/${s.phone}`, "chat", "Signal"));
    if (!s.own) {
      const form = document.createElement("form");
      form.method = "post";
      form.action = `pedir/${s.id}/`;
      form.innerHTML = `<input type="hidden" name="csrfmiddlewaretoken"><button type="submit">${icon("refresh")}Pedir ubicación</button>`;
      form.firstElementChild.value = csrf();
      links.append(form);
    }
    li.addEventListener("click", (e) => { if (!e.target.closest("a, button, form")) open(s.id, !!s.point); });
    return li;
  }

  async function refresh() {
    const res = await fetch(meta("tracker-state"), { credentials: "same-origin" });
    if (!res.ok) return;
    const data = await res.json();
    setPlaces(map, "places", data.places);
    const withPoint = data.subjects.filter((s) => s.point);
    for (const [id, m] of markers) if (!withPoint.some((s) => s.id === id)) { m.remove(); markers.delete(id); }
    withPoint.forEach(marker);
    list.replaceChildren(...data.subjects.map((s) => card(s, data.places)));
    if (!data.subjects.length) list.innerHTML = '<li class="muted">Nadie todavía.</li>';
    if (!fitted && withPoint.length) {
      fit(map, withPoint.map((s) => [s.point.lon, s.point.lat]));
      fitted = true;
    }
  }
  await refresh();
  setInterval(() => document.hidden || refresh(), 10000); // LOC-01.3: the map shows changes within 10 s
}

// ---- history (LOC-03), heatmap (LOC-04.1), hide a point (DAT-06) ----------------------------------------

// LOC-03.7: two points this far apart in time AND space are a gap (the phone was still in significant mode, or lost
// its fix): a straight line between them would cut through blocks. Move mode sends a point each 1–60 s, so a ride
// never splits; a slow walk with sparse points stays joined because its points are near.
const GAP_S = 120;
const GAP_M = 250;

function splitRoute(pts) {
  const joined = [];
  const gaps = [];
  let run = [];
  for (let i = 0; i < pts.length; i++) {
    const here = [pts[i].lon, pts[i].lat];
    const prev = pts[i - 1];
    if (prev && pts[i].tst - prev.tst > GAP_S && metres([prev.lon, prev.lat], here) > GAP_M) {
      if (run.length > 1) joined.push(run);
      gaps.push([[prev.lon, prev.lat], here]);
      run = [];
    }
    run.push(here);
  }
  if (run.length > 1) joined.push(run);
  return { joined, gaps };
}

function csrf() {
  return document.cookie.match(/csrftoken=([^;]+)/)?.[1] || "";
}

function when(tst) {
  return new Date(tst * 1000).toLocaleString("es-CR", { dateStyle: "short", timeStyle: "medium", hourCycle: HOUR_CYCLE });
}

async function historyPage() {
  const map = await makeMap();
  const empty = { type: "FeatureCollection", features: [] };
  map.addSource("route", { type: "geojson", data: empty });
  map.addSource("route-gaps", { type: "geojson", data: empty });
  map.addSource("route-points", { type: "geojson", data: empty });
  const byZoom = (...stops) => ["interpolate", ["linear"], ["zoom"], ...stops];
  // LOC-03.7: a gap is drawn thin and broken, under the route, so it says "went there" without inventing a path.
  map.addLayer({ id: "route-gap", type: "line", source: "route-gaps",
                 paint: { "line-color": "#70d6ff", "line-width": byZoom(10, 1, 16, 2), "line-opacity": 0.55, "line-dasharray": [2, 3] } });
  map.addLayer({ id: "route-casing", type: "line", source: "route", paint: { "line-color": "#1b1b18", "line-width": byZoom(10, 5, 16, 10) },
                 layout: { "line-join": "round", "line-cap": "round" } });
  map.addLayer({ id: "route-line", type: "line", source: "route", paint: { "line-color": "#70d6ff", "line-width": byZoom(10, 3, 16, 7) },
                 layout: { "line-join": "round", "line-cap": "round" } });
  map.addLayer({
    id: "route-dots", type: "circle", source: "route-points", filter: ["!=", ["get", "zone"], true],
    // Under zoom 16 the dots are gone: close dots merged their outlines into a black line over the color, and on a
    // month of move mode they covered the streets. Zoom 16 is where a user taps one to hide it.
    paint: { "circle-radius": byZoom(15.5, 0, 16.5, 3, 18, 6), "circle-color": "#fff",
             "circle-stroke-color": "#1b1b18", "circle-stroke-width": byZoom(15.5, 0, 16.5, 1, 18, 2) },
  });
  map.addSource("ride", { type: "geojson", data: empty });
  map.addLayer({ id: "ride-casing", type: "line", source: "ride", filter: ["==", ["geometry-type"], "LineString"],
                 paint: { "line-color": "#1b1b18", "line-width": 10 } });
  map.addLayer({ id: "ride-line", type: "line", source: "ride", filter: ["==", ["geometry-type"], "LineString"],
                 paint: { "line-color": "#ea580c", "line-width": 6 } });
  map.addLayer({
    id: "ride-ends", type: "circle", source: "ride", filter: ["==", ["geometry-type"], "Point"],
    paint: { "circle-radius": 9, "circle-color": "#ea580c", "circle-stroke-color": "#1b1b18", "circle-stroke-width": 2 },
  });
  map.addLayer({
    id: "ride-labels", type: "symbol", source: "ride", filter: ["==", ["geometry-type"], "Point"],
    layout: { "text-field": ["get", "end"], "text-font": ["Noto Sans Medium"], "text-size": 12, "text-allow-overlap": true },
    paint: { "text-color": "#fff" },
  });
  map.addLayer({
    id: "heat", type: "heatmap", source: "route-points", layout: { visibility: "none" },
    paint: {
      "heatmap-weight": ["get", "w"],
      "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 8, 8, 16, 40],
      "heatmap-intensity": ["interpolate", ["linear"], ["zoom"], 8, 0.6, 16, 2],
      "heatmap-opacity": 0.8,
    },
  });
  for (const id of ["ride-casing", "ride-line", "ride-ends", "ride-labels"]) map.moveLayer(id);  // above the heat
  const form = document.getElementById("history-form");
  const info = document.getElementById("route-info");
  if (!form) return;
  let own = false;
  let pts = [];          // the points on the map: the summary first, then all of them (LOC-03.8)
  let openRide = null;
  let topSpeeds = [];    // one function per ride row: writes its top speed again from `pts`
  let loading = null;    // the AbortController of the load in progress

  function setView() {
    const heat = form.querySelector("[name=view]:checked").value === "heat";
    map.setLayoutProperty("heat", "visibility", heat ? "visible" : "none");
    // The selected ride stays in both views (it sits above the heat), so the heat shows where it went.
    for (const id of ["route-gap", "route-casing", "route-line", "route-dots"]) map.setLayoutProperty(id, "visibility", heat ? "none" : "visible");
  }

  async function act(id, action) {
    const res = await fetch(`punto/${id}/${action}/`, { method: "POST", headers: { "X-CSRFToken": csrf() }, credentials: "same-origin" });
    if (res.ok) await load(false);
  }

  const hm = (t) => new Date(t * 1000).toLocaleTimeString("es-CR", { hour: "numeric", minute: "2-digit", hourCycle: HOUR_CYCLE });
  const dayOf = (t) => new Date(t * 1000).toLocaleDateString("es-CR", { weekday: "long", day: "numeric", month: "short" });
  const num = (n) => n.toLocaleString("es-CR");

  // DRV-08.5: a ride is drawn from the points this page may show, so it never shows more than the route.
  function showRide(r, refit = true) {
    const inside = pts.filter((p) => p.tst >= r.from && (r.to == null || p.tst <= r.to)).map((p) => [p.lon, p.lat]);
    if (!inside.length) { map.getSource("ride").setData(empty); return; }
    const ends = [{ c: inside[0], end: "A" }, ...(r.to != null ? [{ c: inside.at(-1), end: "B" }] : [])];
    map.getSource("ride").setData({
      type: "FeatureCollection",
      features: [
        { type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: inside } },
        ...ends.map((e) => ({ type: "Feature", properties: { end: e.end }, geometry: { type: "Point", coordinates: e.c } })),
      ],
    });
    if (refit) fit(map, inside, 16);
  }

  async function setType(id, type) {
    const body = new URLSearchParams({ type });
    const res = await fetch(`recorrido/${id}/tipo/`, { method: "POST", body, headers: { "X-CSRFToken": csrf() }, credentials: "same-origin" });
    return res.ok;
  }

  // DRV-08.6: one row per ride, by day. A tap draws it and opens its details; the type is an icon that opens a list.
  const RIDE_ICONS = { on_foot: "walk", bicycle: "bike", driver: "wheel", passenger: "car", motorcycle: "moto", other: "more" };
  const rideIcon = (type) => `#i-${RIDE_ICONS[type] || "help"}`;

  // Top speed: the phone's own speeds are samples, so also take the speed between points at least this far apart
  // in time; nearer pairs are GPS jitter. DRV-08.6: only points the route shows.
  const TOP_SPEED_MIN_GAP_S = 20;
  function rideStats(r) {
    const inside = pts.filter((p) => p.tst >= r.from && (r.to == null || p.tst <= r.to));
    const speeds = inside.filter((p) => p.speed_kmh != null).map((p) => p.speed_kmh);
    for (let i = 1; i < inside.length; i++) {
      const dt = inside[i].tst - inside[i - 1].tst;
      if (dt >= TOP_SPEED_MIN_GAP_S) speeds.push((metres([inside[i - 1].lon, inside[i - 1].lat], [inside[i].lon, inside[i].lat]) / dt) * 3.6);
    }
    const end = r.to ?? Date.now() / 1000;
    return { mins: Math.max(1, Math.round((end - r.from) / 60)), top: speeds.length ? Math.round(Math.max(...speeds)) : null };
  }

  function rideType(r, types) {
    const box = document.createElement("span");
    box.className = "ride-type";
    box.innerHTML = '<svg class="i"><use/></svg>';
    const use = box.querySelector("use");
    use.setAttribute("href", rideIcon(r.type));
    box.title = r.label;
    if (!(own && r.to != null && types.length)) {
      box.classList.add("readonly");
      box.setAttribute("role", "img");
      box.setAttribute("aria-label", r.label);
      return box;
    }
    // A transparent select over the icon: closed it shows the icon, open it shows the names.
    const sel = document.createElement("select");
    sel.setAttribute("aria-label", "Tipo de recorrido");
    for (const [v, label] of types) sel.append(new Option(label, v, false, v === r.type));
    sel.onchange = async () => {
      if (!(await setType(r.id, sel.value))) { sel.value = r.type; return; }
      r.type = sel.value;
      r.label = sel.selectedOptions[0].text;
      use.setAttribute("href", rideIcon(r.type));
      box.title = r.label;
    };
    box.append(sel);
    return box;
  }

  function showRides(rides, types) {
    openRide = null;
    topSpeeds = [];
    const ul = document.getElementById("rides-list");
    ul.replaceChildren();
    let day = null;
    for (const r of rides) {
      if (dayOf(r.from) !== day) {
        day = dayOf(r.from);
        ul.append(Object.assign(document.createElement("li"), { className: "day", textContent: day }));
      }
      const li = document.createElement("li");
      li.className = "ride";
      const head = Object.assign(document.createElement("button"), { type: "button", className: "ride-head" });
      head.setAttribute("aria-expanded", "false");
      head.innerHTML = '<span class="ride-when"></span><span class="ride-facts"></span><svg class="i chev"><use href="#i-chev"/></svg>';
      head.querySelector(".ride-when").textContent = r.to == null ? `${hm(r.from)} – en curso` : `${hm(r.from)} – ${hm(r.to)}`;
      head.querySelector(".ride-facts").textContent =
        `${num(r.km)} km${r.kmh != null ? ` · promedio ${num(r.kmh)} km/h` : ""}`;
      const more = document.createElement("dl");
      more.className = "ride-more";
      more.hidden = true;
      const s = rideStats(r);
      for (const [k, v] of [
        ["Duración", `${num(s.mins)} min`],
        ["Distancia", `${num(r.km)} km`],
        ["Velocidad promedio", r.kmh != null ? `${num(r.kmh)} km/h` : "—"],
        ["Velocidad máxima", s.top != null ? `${num(s.top)} km/h` : "—"],
      ]) more.append(Object.assign(document.createElement("dt"), { textContent: k }), Object.assign(document.createElement("dd"), { textContent: v }));
      const top = more.lastElementChild;
      topSpeeds.push(() => { const t = rideStats(r).top; top.textContent = t != null ? `${num(t)} km/h` : "—"; });
      head.onclick = () => {
        const opening = more.hidden;
        for (const o of ul.querySelectorAll(".ride-more")) o.hidden = true;
        for (const h of ul.querySelectorAll(".ride-head")) h.setAttribute("aria-expanded", "false");
        more.hidden = !opening;
        head.setAttribute("aria-expanded", String(opening));
        openRide = opening ? r : null;
        if (opening) showRide(r); else map.getSource("ride").setData(empty);
      };
      li.append(head, rideType(r, types), more);
      ul.append(li);
    }
    document.getElementById("rides-box").hidden = !rides.length;
  }

  function showHidden(list) {
    const box = document.getElementById("hidden-box");
    const ul = document.getElementById("hidden-list");
    ul.replaceChildren();
    for (const h of list) {
      const li = document.createElement("li");
      li.textContent = `${when(h.tst)} `;
      const b = Object.assign(document.createElement("button"), { className: "link", textContent: "Mostrar de nuevo", type: "button" });
      b.onclick = () => act(h.id, "show");
      li.append(b);
      ul.append(li);
    }
    box.hidden = !list.length;
  }

  // LOC-03.8: a new range shows its summary first, then every point. After hiding a point the map already has the
  // detail, so only the full route loads. A newer load stops the older one, so a slow answer never draws over it.
  async function load(newRange = true) {
    loading?.abort();
    const ctl = loading = new AbortController();
    const q = new URLSearchParams(new FormData(form));
    const get = async (extra = "") => {
      const res = await fetch(`${meta("tracker-route")}?${q}${extra}`, { credentials: "same-origin", signal: ctl.signal });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return res.json();
    };
    let stale = newRange;  // the map still shows the range or person from before
    try {
      if (newRange) draw(await get("&summary=1"), { rides: true, refit: true, summary: true });
      stale = false;
      draw(await get(), { rides: !newRange });
    } catch {
      if (ctl.signal.aborted) return;
      if (stale) draw({ geometry: { coordinates: [] }, properties: { points: [], own: false, hidden: [], zones: [], rides: [], ride_types: [] } }, { rides: true });
      info.textContent = stale ? "No se pudo cargar la ruta." : "No se pudo cargar la ruta completa.";
    }
  }

  function draw(feature, { rides = false, refit = false, summary = false }) {
    pts = feature.properties.points;
    own = feature.properties.own;
    const { joined, gaps } = splitRoute(pts);
    map.getSource("route").setData({ type: "Feature", properties: {}, geometry: { type: "MultiLineString", coordinates: joined } });
    map.getSource("route-gaps").setData({ type: "Feature", properties: {}, geometry: { type: "MultiLineString", coordinates: gaps } });
    map.setPaintProperty("route-gap", "line-color", colorOf(form.querySelector("[name=subject]").value));
    map.setPaintProperty("route-line", "line-color", colorOf(form.querySelector("[name=subject]").value));
    map.getSource("route-points").setData({
      type: "FeatureCollection",
      features: [
        ...pts.map((p) => ({ type: "Feature", properties: { id: p.id, tst: p.tst, acc: p.acc, w: p.w }, geometry: { type: "Point", coordinates: [p.lon, p.lat] } })),
        // Privacy zones (PRV-03): heat only, never dots, so no one can click into a zone.
        ...feature.properties.zones.map((z) => ({ type: "Feature", properties: { zone: true, w: z.w }, geometry: { type: "Point", coordinates: [z.lon, z.lat] } })),
      ],
    });
    info.textContent = summary ? "Cargando el detalle…" : pts.length ? `${pts.length} punto${pts.length === 1 ? "" : "s"}.` : "Sin puntos en esas fechas.";
    document.getElementById("hide-help").hidden = !own || !pts.length;
    showHidden(feature.properties.hidden);
    if (rides) {
      map.getSource("ride").setData(empty);
      showRides(feature.properties.rides, feature.properties.ride_types);
    } else {  // same rides, more points: keep the list, so an open ride or type menu stays open
      for (const update of topSpeeds) update();
      if (openRide) showRide(openRide, false);
    }
    setView();
    if (refit) fit(map, feature.geometry.coordinates, 16);
  }

  map.on("click", "route-dots", (e) => {
    const f = e.features[0].properties;
    const div = document.createElement("div");
    div.append(Object.assign(document.createElement("div"), { textContent: when(f.tst) }));
    if (f.acc != null) div.append(Object.assign(document.createElement("div"), { className: "muted", textContent: `±${f.acc} m` }));
    if (own) {
      const b = Object.assign(document.createElement("button"), { className: "link danger", textContent: "Ocultar este punto", type: "button" });
      const popup = new maplibregl.Popup().setLngLat(e.lngLat).setDOMContent(div).addTo(map);
      b.onclick = async () => { popup.remove(); await act(f.id, "hide"); };
      div.append(b);
      return;
    }
    new maplibregl.Popup().setLngLat(e.lngLat).setDOMContent(div).addTo(map);
  });
  map.on("mouseenter", "route-dots", () => { map.getCanvas().style.cursor = "pointer"; });
  map.on("mouseleave", "route-dots", () => { map.getCanvas().style.cursor = ""; });
  // LOC-03.9: each change loads at once. A half-typed year (0002) is under the field's `min`, so it loads nothing.
  // A date waits 0.6 s: typing day 12 passes through day 1, and each load of a shared person is a row in their read log.
  let wait = null;
  form.addEventListener("change", (e) => {
    if (e.target.name === "view") { setView(); return; }
    clearTimeout(wait);
    if (form.checkValidity() && form.from.value <= form.to.value) { wait = setTimeout(load, e.target.type === "date" ? 600 : 0); return; }
    info.textContent = "Revise las fechas.";
  });

  // LOC-03.5: a preset sets the dates and loads at once; "Personalizado" shows the two date fields.
  const iso = (d) => d.toLocaleDateString("en-CA");  // YYYY-MM-DD in local time
  for (const b of document.querySelectorAll("#range-presets button")) {
    b.onclick = () => {
      for (const o of document.querySelectorAll("#range-presets button")) o.setAttribute("aria-pressed", String(o === b));
      const custom = b.dataset.days === "custom";
      document.getElementById("custom-range").hidden = !custom;
      if (custom) return;
      const to = new Date();
      const from = new Date(to);
      from.setDate(to.getDate() - Number(b.dataset.days));
      form.querySelector("[name=from]").value = iso(from);
      form.querySelector("[name=to]").value = iso(to);
      load();
    };
  }
  await load();
}

// ---- places ----------------------------------------------------------------------------------------------

async function placesPage() {
  const map = await makeMap();
  addPlaceLayers(map, "saved");
  addPlaceLayers(map, "draft");
  const saved = [...document.querySelectorAll("[data-place]")].map((el) => JSON.parse(el.dataset.place));
  setPlaces(map, "saved", saved);
  fit(map, saved.map((p) => [p.lon, p.lat]));

  const form = document.getElementById("place-form");
  const radius = form.querySelector("[name=radius_m]");
  const field = (n) => form.querySelector(`[name=${n}]`);
  let corners = [];
  let centre = null;
  const shape = () => form.querySelector("[name=shape]:checked").value;
  // PRV-01.10: the form keeps a privacy zone inside the cap, so the server never has to refuse it.
  const zoneMax = Number(form.dataset.zoneMax);
  const hint = document.getElementById("zone-hint");
  const isZone = () => field("kind").value === "privacy";
  const polySize = (cs) => {  // same measure as domain.zone_size_m: center = mean of the corners
    const c = [cs.reduce((s, p) => s + p[0], 0) / cs.length, cs.reduce((s, p) => s + p[1], 0) / cs.length];
    return Math.max(...cs.map((p) => metres(c, p)));
  };
  function capZone() {
    hint.hidden = true;
    if (!isZone()) { radius.max = 50000; return; }
    radius.max = zoneMax;
    if (Number(radius.value) > zoneMax) {
      radius.value = zoneMax;
      hint.textContent = `Una zona privada mide como máximo ${zoneMax} m. El radio se ajustó a ${zoneMax} m.`;
      hint.hidden = false;
    }
  }

  function draw() {
    let features = [];
    if (shape() === "circle" && centre) features = [placeFeature({ lat: centre[1], lon: centre[0], radius_m: Number(radius.value) || 100 })];
    if (shape() === "polygon" && corners.length >= 3) features = [placeFeature({ polygon: corners.map(([lo, la]) => [la, lo]) })];
    if (shape() === "polygon" && corners.length && corners.length < 3) {
      features = corners.map((c) => placeFeature({ lat: c[1], lon: c[0], radius_m: 8 }));
    }
    map.getSource("draft").setData({ type: "FeatureCollection", features });
    field("polygon").value = shape() === "polygon" && corners.length >= 3 ? JSON.stringify(corners.map(([lo, la]) => [la, lo])) : "";
    const c = shape() === "polygon" ? corners[0] : centre;
    field("lat").value = c ? c[1].toFixed(6) : "";
    field("lon").value = c ? c[0].toFixed(6) : "";
    document.getElementById("radius-row").hidden = shape() === "polygon";
  }
  map.on("click", (e) => {
    const p = [e.lngLat.lng, e.lngLat.lat];
    if (shape() === "polygon") {
      if (isZone() && corners.length >= 2 && polySize([...corners, p]) > zoneMax) {
        hint.textContent = `Esa esquina deja la zona privada en más de ${zoneMax} m desde el centro. Toque más cerca.`;
        hint.hidden = false;
        return;
      }
      corners.push(p);
    } else centre = p;
    capZone();
    draw();
  });
  // LOC-12: "Usar" draws the suggested circle; the user names it and saves.
  for (const li of document.querySelectorAll("[data-suggest]")) {
    li.querySelector("button").onclick = () => {
      const g = JSON.parse(li.dataset.suggest);
      form.querySelector("[name=shape][value=circle]").checked = true;
      centre = [g.lon, g.lat];
      radius.value = g.radius_m;
      capZone();
      draw();
      map.flyTo({ center: centre, zoom: 16 });
      field("name").focus();
    };
  }
  form.addEventListener("change", (e) => {
    // Switching to a privacy zone with a polygon already too big: start the drawing again.
    if (e.target.name === "kind" && isZone() && corners.length >= 3 && polySize(corners) > zoneMax) {
      corners = [];
      capZone();
      hint.textContent = `El polígono medía más de ${zoneMax} m desde el centro. Dibújelo de nuevo, más pequeño.`;
      hint.hidden = false;
    } else capZone();
    draw();
  });
  radius.addEventListener("input", () => { capZone(); draw(); });
  document.getElementById("clear-shape").onclick = () => { corners = []; centre = null; draw(); };
  capZone();
  draw();
}

// The panel over the map: the handle makes it small (only the title) or large again.
for (const h of document.querySelectorAll(".handle")) {
  h.onclick = () => {
    const aside = h.closest("aside");
    const small = aside.classList.toggle("small");
    h.setAttribute("aria-expanded", String(!small));
    if (!small) aside.scrollTop = 0;
  };
}

const pages = { map: livePage, history: historyPage, places: placesPage };
pages[document.body.dataset.page]?.().catch((err) => console.error(err));
