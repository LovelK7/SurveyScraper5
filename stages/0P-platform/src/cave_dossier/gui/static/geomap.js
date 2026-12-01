// 4G – the locality map (4G project 0001, T6). Loaded after app.js.
//
// The cave's entrance on DGU TK25 with the DMV hillshade over it, the RGI
// names around it by scale tier (mikro / lokalno / regionalno – RGI has no
// extents, so a regional name's distance means nothing), and the names that
// go into the OSZ's Lokalitet. Ticking a name in the list or clicking it on
// the map changes the choice; "Spremi izbor" writes lokalitet-objekt.json into
// the cave's SB_ folder, which then outranks SB and the automatic pick
// (user, 2026-12-01, D1–D3). The data is `cavedossier geo map <broj>`'s
// map.json; this page never computes geography.
//
// render() rebuilds the page often, so the Leaflet map lives in one DOM node
// per cave (G.el) that every render re-appends – the map survives it.
"use strict";

const TK25_WMS = "https://geoportal.dgu.hr/services/tk/ows";
const GEO_TIERS = [[1, "Mikro – do 2 km"], [2, "Lokalno – do 5 km"], [3, "Regionalno"]];
const GEO_SOURCE = { operator: "tvoj izbor", sb: "iz SB-a", "geo-rgi": "automatski (RGI)" };
const GEO_LABELLED = 8;   // permanent labels: the chosen names + this many nearest eligible ones

let G = null;   // { broj, data, choice, hasLeaf, sel: [names], dirty, busy, error, map, el, ... }

function geoFold(s) {
  return (s || "").normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/\s+/g, " ").trim();
}
function geoDist(m) {
  if (m === null || m === undefined) return "";
  return m < 1000 ? `${Math.round(m)} m` : `${(m / 1000).toFixed(1).replace(".", ",")} km`;
}
// A regional name's distance means nothing (RGI has no extents), so it says
// why it is offered instead (regional.py, D8/D9).
function geoWhere(t) {
  if (t.tier === 3) {
    if (t.source === "otok") return "objekt je na otoku";
    if (t.source === "zasticeno-podrucje") return "objekt je unutar granice";
    if (t.source === "sb-susjedi") return `${t.support} susjednih u SB-u`;
    return t.distance_m === null ? "" : `točka imena ${geoDist(t.distance_m)}`;
  }
  return `${t.tier === 2 ? "≈ " : ""}${geoDist(t.distance_m)} ${t.bearing || ""}`.trim();
}

// ── data ─────────────────────────────────────────────────────────────
function geoEnsure() {
  if (S.broj === null) { G = null; return; }
  if (G && G.broj === S.broj) return;
  if (G && G.map) G.map.remove();
  G = { broj: S.broj, data: null, choice: null, hasLeaf: false, sel: null, dirty: false,
        busy: "Učitavam kartu…", error: null, map: null, el: null };
  const broj = G.broj;
  api(`geo-map?broj=${broj}`).then(r => {
    if (!G || G.broj !== broj) return;
    geoTake(r);
    // Cached data shows at once; a build then checks it against SB (≈ 3 s
    // when nothing changed) – or makes it, the first time.
    geoBuild(false, !!r.data);
  }).catch(e => { if (G && G.broj === broj) { G.busy = null; G.error = e.message; render(); } });
}

function geoTake(r) {
  const before = G.data && JSON.stringify(G.data.inputs);
  G.data = r.data || G.data;
  G.choice = r.choice;
  G.hasLeaf = r.has_leaf;
  if (!G.dirty) G.sel = geoInitialSelection();
  if (G.map && JSON.stringify((G.data || {}).inputs) !== before) geoDrawData();
}

function geoBuild(force, quiet) {
  const broj = G.broj;
  G.busy = quiet ? "Provjeravam podatke…" : "Izrađujem kartu (prvi put ~10 s)…";
  G.error = null;
  render();
  api("geo-map", { broj, force }).then(r => {
    if (!G || G.broj !== broj) return;
    G.busy = null;
    geoTake(r);
    render();
  }).catch(e => {
    if (!G || G.broj !== broj) return;
    G.busy = null;
    G.error = e.message;
    render();
  });
}

function geoInitialSelection() {
  if (G.choice && G.choice.names) return [...G.choice.names];
  return G.data ? [...G.data.lokalitet.effective] : [];
}

// D3 (user, 2026-12-01): small → regional, by distance within a tier.
// A name with no RGI row (an SB token RGI does not know) counts as mikro, last.
function geoOrdered(names) {
  const rank = n => {
    const rows = ((G.data || {}).toponyms || []).filter(t => geoFold(t.name) === geoFold(n));
    if (!rows.length) return [1, 1e9];
    const t = rows.reduce((a, b) => (a.tier < b.tier || (a.tier === b.tier && a.distance_m <= b.distance_m) ? a : b));
    return [t.tier, t.distance_m ?? 1e9];
  };
  return [...names].sort((a, b) => { const x = rank(a), y = rank(b); return x[0] - y[0] || x[1] - y[1]; });
}

function geoIsSel(name) { return (G.sel || []).some(n => geoFold(n) === geoFold(name)); }

function geoToggle(name) {
  if (geoIsSel(name)) G.sel = G.sel.filter(n => geoFold(n) !== geoFold(name));
  else G.sel = [...(G.sel || []), name];
  G.sel = geoOrdered(G.sel);
  const saved = geoOrdered(geoInitialSelection());
  G.dirty = JSON.stringify(G.sel.map(geoFold)) !== JSON.stringify(saved.map(geoFold));
  geoStyleMarkers();
  render();
}

async function geoSave(reset) {
  const d = G.data;
  const items = reset ? [] : G.sel.map(n => {
    const t = (d.toponyms || []).find(x => geoFold(x.name) === geoFold(n));
    return t ? { name: t.name, rgi_id: t.id, tier: t.tier, distance_m: t.distance_m } : { name: n };
  });
  try {
    const r = await api("geo-lokalitet", { broj: G.broj, names: reset ? [] : G.sel, reset: !!reset, items,
                                           point: { x: d.entrance.x, y: d.entrance.y } });
    G.choice = r.choice;
    G.dirty = false;
    G.sel = geoInitialSelection();
    geoStyleMarkers();
    toast(reset ? "Lokalitet je opet automatski (SB ili RGI)." : "Izbor lokaliteta spremljen u mapu objekta.");
    render();
  } catch (e) { toast(e.message, true); }
}

// ── the map ──────────────────────────────────────────────────────────
function geoMapNode() {
  if (G.el) return G.el;
  G.el = h("div", { class: "geomap" });
  const map = L.map(G.el, { zoomControl: true, attributionControl: true });
  G.map = map;
  map.createPane("hillshade").style.zIndex = 250;   // over the base map, under the marks
  const tk = L.tileLayer.wms(TK25_WMS, {
    layers: "TK25", format: "image/png", version: "1.3.0", transparent: false,
    maxZoom: 19, attribution: "TK25 © DGU (geoportal.dgu.hr)",
  });
  const none = L.layerGroup();
  let loaded = 0, failed = 0;
  tk.on("tileload", () => { loaded++; });
  tk.on("tileerror", () => {
    failed++;
    if (failed === 4 && loaded === 0 && map.hasLayer(tk)) {
      map.removeLayer(tk); none.addTo(map);
      G.offline = true;
      render();
    }
  });
  tk.addTo(map);
  G.layers = { tk, none, data: L.layerGroup().addTo(map), rings: L.layerGroup().addTo(map),
               outline: L.layerGroup().addTo(map), shade: L.layerGroup().addTo(map) };
  L.control.layers({ "TK25 (DGU)": tk, "Bez podloge": none },
                   { "Sjenčanje reljefa (DMV)": G.layers.shade, "Krugovi udaljenosti": G.layers.rings,
                     "Granice (naselje, otok, park)": G.layers.outline }, { collapsed: true }).addTo(map);
  L.control.scale({ imperial: false }).addTo(map);
  geoDrawData();
  return G.el;
}

function geoDrawData() {
  const d = G.data, map = G.map;
  if (!d || !map) return;
  for (const k of ["data", "rings", "outline", "shade"]) G.layers[k].clearLayers();
  const e = d.entrance;
  if (e.lat === null) return;
  const center = L.latLng(e.lat, e.lon);
  G.center = center;

  if (d.hillshade) {
    const url = `/api/geo-hillshade?broj=${G.broj}&t=${encodeURIComponent(TOKEN)}&v=${encodeURIComponent(JSON.stringify(d.inputs || "").length)}`;
    G.shade = L.imageOverlay(url, d.hillshade.bounds, { pane: "hillshade", opacity: geoShadeOpacity(), interactive: false });
    G.layers.shade.addLayer(G.shade);
  }
  for (const r of d.rings_m || []) {
    const auto = r === 1500, search = r === 2000;
    G.layers.rings.addLayer(L.circle(center, { radius: r, color: auto ? "#b45309" : "#5b5440", weight: auto ? 1.6 : 1,
      dashArray: auto ? "6 5" : "2 5", fill: false, interactive: false }));
    const north = L.latLng(e.lat + r / 111320, e.lon);
    const text = auto ? "1,5 km – granica automatskog izbora" : search ? "2 km – radijus pretrage" : geoDist(r);
    G.layers.rings.addLayer(L.marker(north, { interactive: false,
      icon: L.divIcon({ className: "geo-ring-label", html: "", iconSize: null }) })
      .bindTooltip(h("span", {}, text), { permanent: true, direction: "top", className: "geo-ring-tip", offset: [0, 0] }));
  }
  if (d.admin && d.admin.naselje_outline) {
    // Named on the map, or nobody knows what the dashed line is (user, 2026-12-01).
    G.layers.outline.addLayer(geoNamedOutline(d.admin.naselje_outline, `Naselje ${d.admin.naselje || ""}`.trim(),
      { color: "#7c3aed", weight: 1.4, dashArray: "4 4", fill: false }, "naselje", center));
  }
  G.marks = [];
  const eligible = (d.toponyms || []).filter(t => t.eligible && t.tier < 3);
  const nearest = new Set(eligible.slice(0, GEO_LABELLED).map(t => t.id + t.name));
  for (const t of d.toponyms || []) {
    if (t.lat === null) { if (t.extent) G.marks.push({ t, m: L.circleMarker([0, 0]), line: L.polyline([]), always: false, hidden: true }); continue; }
    const m = L.circleMarker([t.lat, t.lon], { radius: 6, weight: 2 });
    m.on("click", () => geoToggle(t.name));
    m.on("mouseover", () => geoHover(t, true));
    m.on("mouseout", () => geoHover(t, false));
    const line = L.polyline([center, [t.lat, t.lon]], { color: "#b45309", weight: 1.5, dashArray: "5 4", interactive: false });
    G.marks.push({ t, m, line, always: nearest.has(t.id + t.name) });
    G.layers.data.addLayer(m);
  }
  const star = L.marker(center, { icon: L.divIcon({ className: "geo-entrance", html: "★", iconSize: [26, 26], iconAnchor: [13, 13] }),
                                  zIndexOffset: 1000, keyboard: false });
  star.bindTooltip(h("span", {}, `SB ${e.broj} ${e.name || ""}`), { permanent: true, direction: "right", offset: [12, 0], className: "geo-entrance-tip" });
  G.layers.data.addLayer(star);
  geoStyleMarkers();
}

function geoStyleMarkers() {
  if (!G || !G.marks) return;
  for (const mk of G.marks) {
    const { t, m, line } = mk;
    if (mk.hidden) {   // an island / protected area: no label point of its own, only its outline
      geoExtent(mk, geoIsSel(t.name));
      continue;
    }
    const chosen = geoIsSel(t.name);
    const style = chosen ? { radius: 7, color: "#7c2d12", fillColor: "#ea580c", fillOpacity: 1, weight: 2 }
      : t.eligible ? { radius: t.tier === 1 ? 5 : 6, color: t.tier === 3 ? "#57534e" : "#9a3412", fillColor: "#fff", fillOpacity: 0.9, weight: 2 }
      : { radius: 3.5, color: "#78716c", fillColor: "#a8a29e", fillOpacity: 0.9, weight: 1 };
    m.setStyle(style);
    m.unbindTooltip();
    const label = h("span", { class: chosen ? "chosen" : t.eligible ? "" : "unsuitable" },
      t.name, h("small", {}, " · " + geoWhere(t)));
    m.bindTooltip(label, { permanent: chosen || (mk.always && t.eligible), direction: "right", offset: [8, 0],
                           className: "geo-tip" + (chosen ? " chosen" : "") });
    if (t.extent) geoExtent(mk, chosen);
    if (chosen && t.tier < 3) {
      if (!G.layers.data.hasLayer(line)) G.layers.data.addLayer(line);
      line.unbindTooltip();
      line.bindTooltip(geoDist(t.distance_m), { permanent: true, direction: "center", className: "geo-dist" });
    } else if (G.layers.data.hasLayer(line)) G.layers.data.removeLayer(line);
  }
}

// A chosen regional name with an extent (island, park) shows its boundary,
// named like "Park prirode Velebit" / "Otok Krk".
function geoExtent(mk, chosen) {
  const t = mk.t;
  if (!mk.outline) {
    const kind = t.source === "otok" ? "Otok" : (t.vrsta ? t.vrsta[0].toUpperCase() + t.vrsta.slice(1) : "");
    mk.outline = geoNamedOutline(t.extent, `${kind} ${t.name}`.trim(),
      { color: "#7c2d12", weight: 1.5, dashArray: "8 6", fill: true, fillOpacity: 0.04 }, "extent", G.center);
  }
  if (chosen && !G.layers.outline.hasLayer(mk.outline)) G.layers.outline.addLayer(mk.outline);
  if (!chosen && G.layers.outline.hasLayer(mk.outline)) G.layers.outline.removeLayer(mk.outline);
}

// An outline plus its name, the label on the nearest boundary point at least
// GEO_OUTLINE_LABEL_M from the entrance: in view at the first zoom, but not on
// top of the entrance's own label when the cave sits near the boundary
// (SB 357, SB 244). Falls back to the nearest point of all.
const GEO_OUTLINE_LABEL_M = 800;
function geoNamedOutline(geojson, text, style, kind, near) {
  const group = L.layerGroup([L.geoJSON(geojson, { style, interactive: false })]);
  let best = null, nearest = null;
  const cosLat = Math.cos((near ? near.lat : 45) * Math.PI / 180);
  const visit = c => {
    if (typeof c[0] === "number") {
      if (!near) { best = best || c; return; }
      const d = Math.hypot((c[0] - near.lng) * cosLat, c[1] - near.lat) * 111320;
      if (!nearest || d < nearest.d) nearest = Object.assign([c[0], c[1]], { d });
      if (d >= GEO_OUTLINE_LABEL_M && (!best || d < best.d)) best = Object.assign([c[0], c[1]], { d });
    } else c.forEach(visit);
  };
  visit(geojson.coordinates || []);
  best = best || nearest;
  if (best && text) {
    group.addLayer(L.marker([best[1], best[0]], { interactive: false, keyboard: false,
        icon: L.divIcon({ className: "geo-ring-label", html: "", iconSize: null }) })
      .bindTooltip(h("span", {}, text), { permanent: true, direction: "center", className: "geo-outline-tip " + kind }));
  }
  return group;
}

function geoHover(t, on) {
  for (const row of document.querySelectorAll(".geo-row")) {
    if (row.dataset.key === t.id + t.name) row.classList.toggle("hot", on);
  }
  const mk = (G.marks || []).find(x => x.t === t);
  if (mk) { mk.m.setRadius(on ? 10 : (geoIsSel(t.name) ? 7 : 5)); if (on) mk.m.openTooltip(); }
}

function geoShadeOpacity() {
  const v = parseFloat(recall("cd.geo.shade"));
  return Number.isFinite(v) ? v : 0.6;
}

// ── the page ─────────────────────────────────────────────────────────
function renderGeoMap() {
  if (S.broj === null) return [];
  geoEnsure();
  if (!G) return [];
  const out = [h("h3", { class: "group-title" }, "Karta lokaliteta", helpBtn("geomap"))];
  if (typeof L === "undefined") return [...out, h("div", { class: "card note" }, "Leaflet nije učitan – karta se ne može prikazati.")];
  const d = G.data;
  const bar = h("div", { class: "geo-bar" },
    h("label", { class: "geo-shade" }, "Sjenčanje",
      h("input", { type: "range", min: "0", max: "1", step: "0.05", value: String(geoShadeOpacity()),
        oninput: ev => { store("cd.geo.shade", ev.target.value); if (G.shade) G.shade.setOpacity(+ev.target.value); } })),
    h("span", { class: "spacer" }),
    G.busy ? h("span", { class: "muted geo-busy" }, G.busy) : null,
    h("button", { class: "btn ghost", disabled: !!G.busy && !G.data, onclick: () => geoBuild(true, false),
                  title: "Ponovo izradi podatke karte (cavedossier geo map --force)" }, "⟳ Osvježi"));
  const notes = [];
  if (G.error) notes.push(h("div", { class: "warnline" }, G.error));
  if (G.offline) notes.push(h("div", { class: "muted" }, "TK25 nije dohvatljiv (nema mreže?) – prikazano sjenčanje bez podloge."));
  for (const n of (d && d.notes) || []) notes.push(h("div", { class: "muted geo-note" }, "! " + n));

  if (!d) return [...out, h("div", { class: "card" }, bar, ...notes)];
  const node = geoMapNode();
  // Size and first view only once the node is in the page: fitting a detached
  // (0 × 0) map zooms out to the whole world.
  setTimeout(() => {
    if (!G || !G.map || !G.el.isConnected) return;
    G.map.invalidateSize();
    if (!G.fitted && G.center) { G.map.fitBounds(G.center.toBounds(2 * 2200)); G.fitted = true; }
  }, 0);
  out.push(h("div", { class: "card geo-card" }, bar,
    h("div", { class: "geo-wrap" }, node, geoSidebar(d)),
    geoFacts(d), ...notes));
  return out;
}

function geoSidebar(d) {
  const lok = d.lokalitet;
  const source = G.dirty ? null : (G.choice ? "operator" : lok.source);
  const warn = (G.sel || []).map(n => (d.toponyms || []).find(t => geoFold(t.name) === geoFold(n)))
    .filter(t => t && !t.eligible).map(t => `${t.name}: ${t.reason}`);
  const head = h("div", { class: "geo-lok" },
    h("div", { class: "geo-lok-title" }, "Lokalitet u OSZ-u"),
    h("div", { class: "geo-lok-value" }, (G.sel || []).join(", ") || "–"),
    h("div", { class: "chips" },
      G.dirty ? h("span", { class: "chip warn" }, "nespremljeno")
              : source ? h("span", { class: "chip on" }, GEO_SOURCE[source] || source) : null,
      h("span", { class: "chip" }, "SB: " + (lok.sb || "–"))),
    ...warn.map(w => h("div", { class: "warnline" }, w)),
    h("div", { class: "row geo-actions" },
      h("button", { class: "btn primary", disabled: !G.dirty || !G.hasLeaf, onclick: () => geoSave(false),
                    title: G.hasLeaf ? "Sprema lokalitet-objekt.json u mapu objekta" : "Objekt još nema svoju mapu SB_…" }, "Spremi izbor"),
      G.dirty ? h("button", { class: "btn ghost", onclick: () => { G.dirty = false; G.sel = geoInitialSelection(); geoStyleMarkers(); render(); } }, "Poništi") : null,
      G.choice && !G.dirty ? h("button", { class: "btn ghost", onclick: () => geoSave(true),
                                          title: "Briše tvoj izbor; vrijedi SB, a bez njega automatski izbor" }, "Vrati na automatski") : null),
    G.hasLeaf ? null : h("div", { class: "muted" }, "Objekt nema mapu SB_… – izbor se nema kamo spremiti."));

  const groups = [];
  for (const [tier, title] of GEO_TIERS) {
    const rows = (d.toponyms || []).filter(t => t.tier === tier);
    const good = rows.filter(t => t.eligible), bad = rows.filter(t => !t.eligible);
    if (!rows.length) continue;
    groups.push(h("div", { class: "geo-group" }, h("div", { class: "geo-group-title" }, title, h("span", { class: "muted" }, ` (${good.length})`)),
      ...good.map(geoRow),
      bad.length ? h("details", { class: "geo-bad" }, h("summary", {}, `neprikladni (${bad.length})`), ...bad.map(geoRow)) : null));
  }
  if (lok.sb_unmatched && lok.sb_unmatched.length) {
    groups.push(h("div", { class: "geo-group" }, h("div", { class: "geo-group-title" }, "Iz SB-a, nema u RGI-ju blizu"),
      ...lok.sb_unmatched.map(n => h("label", { class: "geo-row" },
        h("input", { type: "checkbox", checked: geoIsSel(n), onchange: () => geoToggle(n) }),
        h("span", { class: "geo-name" }, n), h("span", { class: "geo-where muted" }, "SB")))));
  }
  return h("div", { class: "geo-side" }, head, h("div", { class: "geo-list" }, ...groups));
}

function geoRow(t) {
  const row = h("label", { class: "geo-row" + (t.eligible ? "" : " unsuitable"), title: t.reason || t.vrsta || "",
                           onmouseenter: () => geoHover(t, true), onmouseleave: () => geoHover(t, false) },
    h("input", { type: "checkbox", checked: geoIsSel(t.name), onchange: () => geoToggle(t.name) }),
    h("span", { class: "geo-name" }, t.name, t.auto ? h("span", { class: "geo-auto", title: "automatski izbor" }, " ★") : null,
      h("small", {}, t.vrsta || "")),
    h("span", { class: "geo-where" }, geoWhere(t)));
  row.dataset.key = t.id + t.name;
  return row;
}

function geoFacts(d) {
  const e = d.entrance, a = d.admin || {};
  const z = v => (v === null || v === undefined ? "–" : `${Math.round(v)} m`);
  return h("div", { class: "geo-facts muted" },
    `HTRS96 X ${Math.round(e.x)} · Y ${Math.round(e.y)}`, " · ",
    `φ ${e.lat} λ ${e.lon}`, " · ",
    `Kota SB ${z(e.z_sb)} / DMV ${z(e.z_dmv)}`, " · ",
    `${a.zupanija || "–"} · ${a.opcina || "–"} · Najbliže mjesto ${a.najblize_mjesto || "–"}`);
}
