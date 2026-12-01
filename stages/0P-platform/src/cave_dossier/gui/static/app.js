// Speleo nadzorna ploča — the page. Everything it can run comes from
// /api/catalog, and each cave's workflow comes from /api/cave/<broj>
// (gui/workflow.py). This file only knows how to draw them.
"use strict";

const TOKEN = window.CD_TOKEN;
const S = {
  summary: null, catalog: null, caves: [], unprefixed: [], queue: {},
  docs: {}, lastStage: null,  // docs: path -> {text} | {error} | {loading}
  sbIndex: null,              // {rows, error} | {loading} — every SB row, for the picker
  menuIdx: -1,
  broj: null, cave: null, tab: "home",
  dossier: null,              // {broj, data, error, loading}
  predaja: null,              // {broj, data, error, loading} — 6P's plan
  jobs: new Map(), activeJob: null, noConfirm: false, polling: false,
};

// Which intake-leaf file kinds a catalog `file_kind` accepts (mirrors state.FILE_KINDS).
const FILE_KINDS = {
  raw: ["raw"], prep: ["prep"], postp: ["postp"], resolved: ["resolved"], survey: ["raw", "prep", "postp", "resolved"],
  zip: ["zip"],
};
const SURVEY_KINDS = new Set(["raw", "prep", "postp", "resolved", "backup"]);
const PHOTO_KINDS = new Set(["photo", "photo_processed"]);

// Files each stage tab lists for the current cave (4F draws a gallery instead).
const STAGE_FILES = {
  "3N": ["raw", "prep", "postp", "resolved", "plan", "profile", "dimenzije", "nacrt", "zip"],
  "4O": ["osz", "doc"],
  "4S": ["sastavnica"],
};

const KIND_LABEL = {
  raw: "sirovi", prep: "_prep", postp: "_postp", resolved: "_postp_resolved", backup: "backup",

  plan: "tlocrt", profile: "profil", dimenzije: "dimenzije", nacrt: "NACRT",
  sastavnica: "sastavnica", osz: "OSZ", doc: "dokument", photo: "foto",
  photo_processed: "foto SB_", pdf: "pdf", zip: "TopoDroid zip", other: "",
};

const STAGE_ICON = {
  home: "home", fast: "star", map3n: "simboli", dekl3n: "deklinacija", udruge: "udruge", "1T": "teren", "2B": "baza", "3N": "nacrt", "4G": "geo", "4I": "karta",
  "4O": "osz", "4F": "foto", "4S": "sastavnica", "5O": "osobe", "5D": "dosje", "6P": "predaja",
};
const DIR_ICON = {
  intake_dir: "inbox", osz_dir: "osz", drawings_dir: "nacrt", statements_dir: "izjava",
  entry_photos_dir: "foto", queued_photos_dir: "foto-red", map_excerpts_dir: "karta",
  runs: "terminal", "sb-sync": "sync",
};
const STATUS = {
  done: { icon: "check", label: "gotovo" },
  stale: { icon: "clock", label: "zastarjelo" },
  todo: { icon: "dot", label: "za napraviti" },
  blocked: { icon: "lock", label: "čeka prethodni korak" },
  optional: { icon: "dot", label: "po potrebi" },
  unknown: { icon: "dot", label: "provjeri" },
  planned: { icon: "dot", label: "planirano" },
};

// ── tiny DOM helpers ─────────────────────────────────────────────────
function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    el.append(kid instanceof Node ? kid : document.createTextNode(hrDash(kid)));
  }
  return el;
}
const SVG_NS = "http://www.w3.org/2000/svg";
function icon(name, cls) {
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("class", "ico" + (cls ? " " + cls : ""));
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(SVG_NS, "use");
  use.setAttribute("href", "#i-" + name);
  svg.append(use);
  return svg;
}
const $ = sel => document.querySelector(sel);

function store(key, value) {
  try { value === null ? localStorage.removeItem(key) : localStorage.setItem(key, value); } catch (_) {}
}
function recall(key) {
  try { return localStorage.getItem(key); } catch (_) { return null; }
}
// "Ne pitaj više" in the confirm dialog switches the run confirmations off for
// every action and recipe, kept across reloads (user, 2026-10-04); Pregled
// shows a line to switch them back on. Deleting a photo always asks.
function setNoConfirm(on) {
  S.noConfirm = on;
  store("cd.noConfirm", on ? "1" : null);
}

function toast(msg, isErr) {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "toast show" + (isErr ? " err" : "");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => { t.className = "toast"; }, isErr ? 6000 : 2600);
}

// ── "?" help: a click opens a short explanation of that part of the page ─
// (texts in help.js). One popover for the whole page, fixed to the viewport,
// so a card's overflow never clips it; any click elsewhere, Esc, scrolling or
// a re-render closes it.
function helpBtn(key, entry) {
  entry = entry || HELP[key];
  if (!entry) return null;
  return h("button", { class: "qhelp", type: "button", "data-help": key, "aria-label": "Pomoć: " + entry.t, "aria-expanded": "false",
    onclick: e => { e.stopPropagation(); toggleHelp(e.currentTarget, entry); } }, "?");
}
function helpBody(entry) {
  return [h("b", { class: "qpop-title" }, entry.t),
    entry.d ? h("p", {}, entry.d) : null,
    entry.s && entry.s.length ? h("ul", {}, ...entry.s.map(x => h("li", {}, x))) : null,
    entry.n ? h("p", { class: "qpop-note" }, entry.n) : null];
}
function toggleHelp(btn, entry) {
  const pop = $("#help-pop");
  const same = helpBtn.open === btn;
  closeHelp();
  if (same) return;
  helpBtn.entry = entry;
  pop.replaceChildren(...helpBody(entry).filter(Boolean));
  pop.hidden = false;
  helpBtn.open = btn;
  btn.setAttribute("aria-expanded", "true");
  btn.classList.add("open");
  const r = btn.getBoundingClientRect(), w = pop.offsetWidth, hgt = pop.offsetHeight;
  const left = Math.max(8, Math.min(window.innerWidth - w - 8, r.left + r.width / 2 - w / 2));
  const below = r.bottom + 8 + hgt <= window.innerHeight - 8;
  pop.style.left = left + "px";
  pop.style.top = (below ? r.bottom + 8 : Math.max(8, r.top - 8 - hgt)) + "px";
  pop.style.setProperty("--arrow", (r.left + r.width / 2 - left) + "px");
  pop.classList.toggle("above", !below);
}
function closeHelp() {
  const btn = helpBtn.open;
  if (!btn) return;
  btn.setAttribute("aria-expanded", "false");
  btn.classList.remove("open");
  helpBtn.open = null;
  $("#help-pop").hidden = true;
}
// After a re-render (a cave or a job finished loading) the open popover
// follows its "?" onto the new page, or closes when that part is gone.
function keepHelp() {
  const btn = helpBtn.open;
  if (!btn || document.contains(btn)) return;
  const twin = document.querySelector(`.qhelp[data-help="${CSS.escape(btn.dataset.help)}"]`);
  const entry = helpBtn.entry;
  closeHelp();
  if (twin) toggleHelp(twin, entry);
}

async function api(path, body) {
  const opts = { headers: { "X-Token": TOKEN } };
  if (body !== undefined) {
    opts.method = "POST";
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const res = await fetch("/api/" + path, opts);
  let data = {};
  try { data = await res.json(); } catch (_) {}
  if (!res.ok) {
    const err = new Error(data.error || res.statusText);
    err.status = res.status;
    throw err;
  }
  return data;
}

// cSurvey takes a while to start and load a survey; the server answers only
// once its window is up, and until then the page shows it is working.
function busy(msg) {
  const t = $("#toast");
  clearTimeout(toast._t);
  t.textContent = msg;
  t.className = "toast show busy";
  document.body.classList.add("busy");
  return () => {
    document.body.classList.remove("busy");
    if (t.classList.contains("busy")) t.className = "toast";
  };
}

async function openTarget(body) {
  const done = body.what === "csurvey" ? busy("Otvaram cSurvey…") : () => {};
  try {
    const r = await api("open", body);
    done();
    if (body.what === "csurvey" && !r.ready) toast("cSurvey se još pokreće – pričekaj njegov prozor.");
  } catch (e) { done(); toast(e.message, true); }
}

const fmtTime = ts => ts ? new Date(ts * 1000).toLocaleString("hr-HR", {
  day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "";
const fmtSize = n => n > 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " kB";
const shortName = s => (s || "").split("_")[0];
const fileName = p => (p || "").split(/[\\/]/).pop();
// Croatian typography: the dash is the en dash. Text the page did not write
// itself (the repo's English Markdown, tool output, SB cells) is shown that way too.
const hrDash = t => String(t ?? "").replace(/—/g, "–");

// ── loading ──────────────────────────────────────────────────────────
async function loadAll(refresh) {
  if (refresh) await api("refresh", {});
  const [summary, catalog, caves] = await Promise.all([
    api("state"), S.catalog ? Promise.resolve(S.catalog) : api("catalog"),
    api("caves" + (refresh ? "?refresh=1" : "")),
  ]);
  S.summary = summary; S.catalog = catalog;
  S.caves = caves.caves; S.unprefixed = caves.unprefixed; S.queue = caves.queue || {};
  if (refresh) { S.dossier = null; S.predaja = null; S.sbIndex = null; }
  renderTopbar();
  renderNav();
  if (S.broj !== null) await loadCave(); else render();
}

async function loadCave() {
  if (S.broj === null) { S.cave = null; renderNav(); render(); return; }
  try {
    S.cave = await api("cave/" + S.broj);
  } catch (e) {
    S.cave = null; toast(e.message, true);
  }
  renderNav();
  render();
}

async function loadDossier(force) {
  if (S.broj === null) return;
  if (!force && S.dossier && S.dossier.broj === S.broj && (S.dossier.data || S.dossier.loading)) return;
  const broj = S.broj;
  S.dossier = { broj, loading: true };
  render();
  try {
    const data = await api("dossier/" + broj);
    if (S.broj === broj) S.dossier = { broj, data };
  } catch (e) {
    if (S.broj === broj) S.dossier = { broj, error: e.message };
  }
  render();
}

function setCave(broj) {
  S.broj = broj;
  S.dossier = null;
  S.predaja = null;
  store("cd.broj", broj === null ? null : String(broj));
  $("#cave-input").value = caveLabel(broj);
  loadCave();
}

// ── cave picker: folders in work first, then every other SB row ──────
const fold = t => String(t || "").normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
function sbRow(broj) {
  return S.sbIndex && S.sbIndex.rows ? S.sbIndex.rows.find(r => r.broj === broj) : null;
}
// The SB name wins over the folder name: folders carry extra words
// ("Platak-Hrđava špilja_Flavio" for SB's "Hrđava špilja").
function caveName(broj) {
  const row = sbRow(broj);
  if (row && row.name) return row.name;
  const info = S.caves.find(c => c.broj === broj);
  return info ? shortName(info.name) : "";
}
function caveLabel(broj) {
  if (broj === null || broj === undefined) return "";
  const info = S.caves.find(c => c.broj === broj);
  if (info) return `${broj} · ${info.name}`;
  const row = sbRow(broj);
  return row ? `${broj} · ${row.name} (nema mapu)` : String(broj);
}
function isDup(broj) {
  return !!(S.sbIndex && S.sbIndex.duplicates && S.sbIndex.duplicates[String(broj)]);
}
function loadSbIndex() {
  if (S.sbIndex) return;
  S.sbIndex = { loading: true };
  api("sb-index").then(d => { S.sbIndex = d; }).catch(e => { S.sbIndex = { rows: [], error: e.message }; })
    .finally(() => {
      if (S.tab === "home") render();
      if (!$("#cave-menu").hidden) renderMenu();
      if (S.broj !== null && document.activeElement !== $("#cave-input")) $("#cave-input").value = caveLabel(S.broj);
    });
}

function menuItems(query) {
  const q = fold(query.trim());
  const hit = (broj, ...texts) => !q || String(broj).startsWith(q) || texts.some(t => fold(t).includes(q));
  const folders = S.caves.filter(c => hit(c.broj, c.name, c.relative));
  const inFolder = new Set(S.caves.map(c => c.broj));
  let others = [];
  if (S.sbIndex && S.sbIndex.rows && q) {
    others = S.sbIndex.rows.filter(r => !inFolder.has(r.broj) && hit(r.broj, r.name, r.syn, r.sue)).slice(0, 60);
  }
  return { folders, others };
}

function renderMenu() {
  const input = $("#cave-input");
  const menu = $("#cave-menu");
  const query = input.dataset.typed === "1" ? input.value : "";
  const { folders, others } = menuItems(query);
  const items = [];
  const option = (broj, name, extra) => {
    const el = h("div", { class: "opt", role: "option", "data-broj": broj,
      onmousedown: e => { e.preventDefault(); pickCave(broj); } },
      h("span", { class: "opt-n" }, broj), h("span", { class: "opt-name" }, name), ...extra);
    items.push(el);
    return el;
  };
  const kids = [h("div", { class: "opt-group" }, `U radu – imaju mapu (${folders.length})`),
    ...folders.map(c => option(c.broj, c.name, [
      isDup(c.broj) ? h("span", { class: "chip dupchip", title: "Više SB redova nosi ovaj broj" }, "⚠ dvostruki broj") : null,
      S.queue[c.broj] ? h("span", { class: "chip" }, `📷 ${S.queue[c.broj]}`) : null,
      c.group ? h("span", { class: "opt-grp" }, c.group) : null]))];
  if (!folders.length) kids.push(h("div", { class: "opt-empty" }, "Nijedna mapa ne odgovara."));
  kids.push(h("div", { class: "opt-group" }, "Ostali objekti u SB-u – nemaju mapu"));
  if (!S.sbIndex || S.sbIndex.loading) kids.push(h("div", { class: "opt-empty" }, "Učitavam SB…"));
  else if (S.sbIndex.error) kids.push(h("div", { class: "opt-empty" }, S.sbIndex.error));
  else if (!query.trim()) kids.push(h("div", { class: "opt-empty" }, `Upiši ime, sinonim, SUE ili Redni broj za pretragu ${S.sbIndex.rows.length} objekata u SB-u.`));
  else if (!others.length) kids.push(h("div", { class: "opt-empty" }, "Ništa u SB-u ne odgovara."));
  else kids.push(...others.map(r => option(r.broj, r.name || "(bez imena)", [
    r.syn ? h("span", { class: "opt-grp" }, r.syn) : null,
    isDup(r.broj) ? h("span", { class: "chip dupchip", title: "Više SB redova nosi ovaj broj" }, "⚠ dvostruki broj") : null,
    S.queue[r.broj] ? h("span", { class: "chip" }, `📷 ${S.queue[r.broj]}`) : null,
    h("span", { class: "chip" }, "nema mape")])));
  menu.replaceChildren(...kids);
  S.menuItems = items;
  S.menuIdx = Math.min(S.menuIdx, items.length - 1);
  items.forEach((el, i) => el.classList.toggle("active", i === S.menuIdx));
}

function openMenu() {
  const menu = $("#cave-menu");
  loadSbIndex();
  S.menuIdx = -1;
  menu.hidden = false;
  $("#cave-input").setAttribute("aria-expanded", "true");
  renderMenu();
}
function closeMenu() {
  $("#cave-menu").hidden = true;
  $("#cave-input").setAttribute("aria-expanded", "false");
  $("#cave-input").dataset.typed = "";
}
function pickCave(broj) {
  closeMenu();
  $("#cave-input").blur();
  if (broj !== S.broj) setCave(broj); else $("#cave-input").value = caveLabel(broj);
}

function setTab(tab) {
  if (S.catalog && S.catalog.stages.some(s => s.label === tab)) S.lastStage = tab;
  S.tab = tab;
  store("cd.tab", tab);
  renderNav();
  render();
  $("#main").scrollTop = 0;
}

// ── top bar + nav ────────────────────────────────────────────────────
function renderTopbar() {
  const sb = S.summary.sb;
  const badge = $("#sb-mode");
  if (!sb) {
    badge.textContent = "SB nije podešen"; badge.className = "badge sandbox";
  } else {
    badge.textContent = "SB " + sb.mode;
    badge.className = "badge " + sb.mode.toLowerCase();
    badge.title = sb.reason ? sb.reason + "\n" + sb.reading : sb.reading;
  }
  $("#btn-open-sb").disabled = !(sb && sb.live_exists);

}

// The sidebar dot of a stage. With an object open it is that object's progress
// in the stage – green only once every step is done (user, 2026-10-21) –
// otherwise the stage's development status from pipeline.yaml.
function navDot(stage) {
  const steps = S.cave && S.cave.workflow ? S.cave.workflow.steps.filter(st => st.stage === stage.label) : [];
  const counted = steps.filter(st => !["optional", "planned"].includes(st.status));
  if (!counted.length) return { cls: stage.status, title: stage.status };
  const done = counted.filter(st => st.status === "done").length;
  const title = `${done}/${counted.length} koraka gotovo`;
  if (counted.some(st => st.status === "stale")) return { cls: "stale", title: title + " – nešto je zastarjelo" };
  return done === counted.length ? { cls: "done", title } : { cls: "todo", title };
}

function renderNav() {
  const item = (id, label, title, dot, sub) => h("button", {
    class: "nav-item" + (S.tab === id ? " active" : "") + (sub ? " sub" : ""), onclick: () => setTab(id), title: label ? `${label} · ${title}` : title,
  }, icon(STAGE_ICON[id] || "dot"), title,
     label ? h("span", { class: "nav-label", style: dot ? "" : "margin-left:auto" }, label) : null,
     dot ? h("span", { class: "dot " + dot.cls, title: dot.title, style: "margin-left:6px" }) : null);
  const kids = [item("home", "", "Pregled"), item("fast", "", "Brze radnje")];
  let group = null;
  const stages = S.catalog ? S.catalog.stages : [];
  for (const s of stages) {
    if (s.parent) continue;                       // listed under its parent below
    if (s.group !== group) { group = s.group; kids.push(h("div", { class: "nav-group" }, group)); }
    kids.push(item(s.label, s.label, s.title, navDot(s)));
    // the registar udruga sits beside the registar osoba (user, 2026-10-04);
    // the data lives in 0P (core/societies.py), so it is not a stage of its own
    if (s.label === "5O") kids.push(item("udruge", "0P", "Udruge"));
    // sub-pages (3N: Mapiranje simbola, Sastavnica) are listed only while the
    // parent or one of them is open
    const children = stages.filter(c => c.parent === s.label);
    const open = S.tab === s.label || children.some(c => c.label === S.tab) || (s.label === "3N" && ["map3n", "dekl3n"].includes(S.tab));
    if (!open) continue;
    if (s.label === "3N") kids.push(item("map3n", "3N", "Mapiranje simbola", null, true),
      item("dekl3n", "3N", "Deklinacija", null, true));
    for (const c of children) kids.push(item(c.label, s.label, c.title, null, true));   // drawn like Mapiranje: indented, the parent's chip
  }
  kids.push(h("div", { class: "nav-group" }, "Dokumentacija"));
  const docItem = (path, title) => h("button", {
    class: "nav-item" + (S.tab === "doc:" + path ? " active" : ""), title: path, onclick: () => setTab("doc:" + path),
  }, icon("book"), title);
  const stage = currentStage();
  if (stage) kids.push(docItem(stage.readme, `README – ${stage.label} ${stage.title}`));
  for (const [path, title] of DOCS) kids.push(docItem(path, title));
  $("#nav").replaceChildren(...kids);
}

// Project docs the sidebar offers beside the current stage's README.
const DOCS = [
  ["prod/README.md", "Upute (prod)"],
  ["ARCHITECTURE.md", "Arhitektura cjevovoda"],
  ["STATUS.md", "Stanje razvoja"],
  ["docs/commands.md", "Sve naredbe"],
  ["docs/design-decisions.md", "Odluke"],
];

// The stage the README entry follows: the open stage tab, the stage whose
// README is open in the viewer, or the last stage visited.
function currentStage() {
  if (!S.catalog) return null;
  const byTab = S.catalog.stages.find(s => s.label === S.tab);
  if (byTab) return byTab;
  if (S.tab.startsWith("doc:")) {
    const byDoc = S.catalog.stages.find(s => s.readme === S.tab.slice(4));
    if (byDoc) return byDoc;
  }
  return S.catalog.stages.find(s => s.label === S.lastStage) || null;
}

// ── page ─────────────────────────────────────────────────────────────
function render() {
  renderPage();
  keepHelp();
}
function renderPage() {
  const main = $("#main");
  if (!S.summary || !S.catalog) { main.replaceChildren(h("div", { class: "empty" }, "Učitavam…")); return; }
  if (S.tab === "home") return main.replaceChildren(...renderHome());
  if (S.tab === "fast") return main.replaceChildren(...renderFast());
  if (S.tab.startsWith("doc:")) return main.replaceChildren(...renderDoc(S.tab.slice(4)));
  if (S.tab === "map3n") return main.replaceChildren(...renderMapping());  // mapping.js
  if (S.tab === "dekl3n") return main.replaceChildren(...renderDeclination());  // declination.js
  if (S.tab === "udruge") return main.replaceChildren(...renderSocieties());
  const stage = S.catalog.stages.find(s => s.label === S.tab);
  if (!stage) return setTab("home");
  main.replaceChildren(...renderStage(stage));
}

function caveInfo() { return S.caves.find(c => c.broj === S.broj); }
function wfStep(id) {
  return S.cave && S.cave.workflow ? S.cave.workflow.steps.find(s => s.id === id) : null;
}

function renderHome() {
  const sum = S.summary;
  const out = [h("div", { class: "page-head" },
    h("div", {}, h("h1", {}, "Pregled", helpBtn("home")),
      h("div", { class: "sub" }, "Trenutni objekt i njegov tijek rada, Speleo baza, mape na Driveu.")))];
  if (sum.settings_error) out.push(h("div", { class: "card note" }, h("b", {}, "Postavke se ne mogu učitati: "), sum.settings_error));
  if (S.noConfirm) out.push(h("p", { class: "help", style: "margin:0 0 10px" },
    "Potvrde prije pokretanja su isključene. ",
    h("button", { class: "btn small ghost", onclick: () => { setNoConfirm(false); toast("Potvrde su ponovno uključene."); render(); } }, "Uključi ponovno")));

  const dups = S.sbIndex && S.sbIndex.duplicates ? Object.entries(S.sbIndex.duplicates) : [];
  if (dups.length) {
    out.push(h("div", { class: "card dup", style: "margin-bottom:14px" },
      h("h2", {}, icon("baza", "lg"), `Redni broj nije jedinstven – ${dups.length}`, helpBtn("dups")),
      h("p", { class: "help" }, "Ove brojeve nosi više SB redova. Broj je identitet objekta (mapa SB_<broj>_, datoteke, sve naredbe), pa se dva objekta stapaju u jedan. Ispravi u SB-u; dotad intake map i intake create odbijaju te brojeve."),
      h("table", { class: "files" }, ...dups.map(([b, names]) => h("tr", {},
        h("td", { class: "kind" }, b), h("td", { class: "name" }, names.join(" · "))))),
      h("div", { class: "row", style: "margin-top:8px" },
        h("button", { class: "btn primary", onclick: () => openTarget({ what: "sb" }) }, icon("sb"), "Otvori SB u Excelu"))));
  }
  out.push(renderCaveCard());

  const grid = h("div", { class: "grid", style: "margin-top:14px" });
  out.push(grid);
  const sbc = sbCard();
  if (sbc) grid.append(sbc);

  if (sum.drive_dirs) {
    const dirBtn = (ico, label, title, disabled, onclick) => h("button", { class: "dirbtn", title, disabled, onclick },
      h("span", { class: "ico-wrap" }, icon(ico, "lg")), h("span", {}, label));
    grid.append(h("div", { class: "card" },
      h("h2", {}, icon("drive", "lg"), "Mape na Driveu", helpBtn("drive")),
      sum.drive_ok ? null : h("div", { class: "errline" }, "Drive nije dostupan: " + (sum.drive_root || "LOCAL_DRIVE_ROOT nije postavljen")),
      h("div", { class: "dirgrid" },
        dirBtn("drive", "Speleo baza SUE", sum.drive_root || "", !sum.drive_ok, () => openTarget({ what: "drive-root" })),
        ...sum.drive_dirs.map(d => dirBtn(DIR_ICON[d.key] || "folder", d.label, d.path || "", !d.exists,
          () => openTarget({ what: "drive", key: d.key })))),
      h("h3", { style: "margin:14px 0 8px" }, "Radni prostor"),
      h("div", { class: "dirgrid" },
        ...sum.workspace_dirs.map(d => dirBtn(DIR_ICON[d.key] || "folder", d.label, d.path || "", false,
          () => openTarget({ what: "workspace", key: d.key })))),
    ));
  }

  grid.append(h("div", { class: "card" },
    h("h2", {}, icon("terminal", "lg"), "Ovo računalo", helpBtn("machine")),
    h("dl", { class: "kv" },
      h("dt", {}, "Radni prostor"), h("dd", { class: "mono" }, sum.workspace || "–"),
      h("dt", {}, "Drive"), h("dd", { class: "mono" }, sum.drive_root || "–"),
      h("dt", {}, "3N alati"), h("dd", { class: "mono" }, sum.tools_dir || h("span", { class: "warnline" }, "nisu pronađeni")),
      h("dt", {}, "cSurvey"), h("dd", { class: "mono" }, sum.csurvey || h("span", { class: "warnline" }, "nije pronađen (CSURVEY_DIR, Drive, C:\\csurvey64)"))),
  ));

  const queued = Object.entries(S.queue).map(([b, n]) => [parseInt(b, 10), n]).sort((a, b) => a[0] - b[0]);
  if (queued.length) {
    grid.append(h("div", { class: "card hl" },
      h("h2", {}, icon("foto-red", "lg"), `Fotografije u redu čekanja (${queued.reduce((t, q) => t + q[1], 0)})`, helpBtn("queue")),
      h("p", { class: "help" }, "Fotografije u !!Fotografije ulaza za istražit koje već nose SB_<broj>_. Odaberi objekt i povuci ih u njegovu mapu (4F)."),
      h("table", { class: "files" }, ...queued.map(([b, n]) => {
        const info = S.caves.find(c => c.broj === b);
        return h("tr", {},
          h("td", { class: "kind" }, String(b)),
          h("td", { class: "name" }, info ? info.name : h("span", { class: "muted" }, "nema mape – povlačenje je napravi")),
          h("td", { class: "kind" }, `📷 ${n}`),
          h("td", { class: "act" }, h("button", { class: "btn small", onclick: () => { setCave(b); setTab("4F"); } }, "Otvori", icon("arrow"))));
      }))));
  }

  if (S.unprefixed.length) {
    grid.append(h("div", { class: "card" },
      h("h2", {}, icon("inbox", "lg"), `Mape bez SB_ prefiksa (${S.unprefixed.length})`, helpBtn("unprefixed")),
      h("p", { class: "help" }, "Ove mape pod !Za digitalizirat još nisu povezane sa SB redom, pa ih birač objekata ne vidi."),
      h("ul", { class: "muted" }, ...S.unprefixed.slice(0, 8).map(p => h("li", {}, p))),
      h("button", { class: "btn", onclick: () => setTab("1T") }, "Poveži u 1T", icon("arrow")),
    ));
  }
  return out;
}

function sbCard() {
  const sb = S.summary.sb;
  if (!sb) return null;
  const live = sb.versions.find(v => v.path === sb.live) || null;
  return h("div", { class: "card hl" },
    h("h2", {}, icon("baza", "lg"), "Speleo baza", helpBtn("sb-card")),
    h("dl", { class: "kv" },
      h("dt", {}, "Živa"), h("dd", {}, sb.live ? fileName(sb.live) : "–"),
      h("dt", {}, "Izmijenjena"), h("dd", {}, live ? fmtTime(live.modified) : "–"),
      h("dt", {}, "Alati čitaju"), h("dd", {}, h("span", { class: "badge " + sb.mode.toLowerCase() }, sb.mode), " ", fileName(sb.reading))),
    sb.reason ? h("div", { class: "warnline" }, "⚠ " + sb.reason + " – čita se zadnja dobra lokalna kopija.") : null,
    sb.newer_than_live.length ? h("div", { class: "warnline" },
      "⚠ Na Driveu postoji novija verzija nego što config.yaml koristi: " + sb.newer_than_live.join(", ") + " – ažuriraj sb.workbook_filename.") : null,
    h("div", { class: "row" },
      h("button", { class: "btn primary", disabled: !sb.live_exists, onclick: () => openTarget({ what: "sb" }) }, icon("sb"), "Otvori SB u Excelu"),
      h("button", { class: "btn", onclick: () => openTarget({ what: "sb", reveal: true }), disabled: !sb.live_exists }, icon("folder"), "Pokaži u mapi"),
      sb.reading !== sb.live ? h("button", { class: "btn ghost", onclick: () => openTarget({ what: "sb-reading" }) }, "Otvori kopiju koju alati čitaju") : null),
    h("p", { class: "help" }, "Dok je SB otvoren u Excelu, alati čitaju lokalnu kopiju (FALLBACK). Zatvori Excel prije pokretanja naredbi ako trebaš najsvježije podatke."),
    sb.versions.length > 1 ? h("details", {}, h("summary", { class: "muted" }, `Sve verzije (${sb.versions.length})`),
      h("table", { class: "files" }, ...sb.versions.map(v => h("tr", {},
        h("td", { class: "name" }, v.name), h("td", { class: "kind" }, fmtTime(v.modified)),
        h("td", { class: "act" }, h("button", { class: "btn small", onclick: () => openTarget({ what: "path", path: v.path }) }, "Otvori")))))) : null,
  );
}

// ── the cave workflow (Pregled) ──────────────────────────────────────
function renderCaveCard() {
  if (S.broj === null) {
    return h("div", { class: "card hl" }, h("h2", {}, icon("home", "lg"), "Trenutni objekt", helpBtn("cave")),
      h("p", { class: "help" }, "Odaberi objekt gore desno (Redni broj ili ime). Ovdje se tada vidi cijeli tijek rada za taj objekt – što je gotovo, što je zastarjelo i što je sljedeće – a sve naredbe na karticama koriste taj broj."),
      h("p", { class: "muted" }, `${S.caves.length} objekata ima mapu SB_<broj>_… pod !Za digitalizirat.`));
  }
  const d = S.cave;
  const info = caveInfo();
  const card = h("div", { class: "card hl wide" });
  const head = h("div", { class: "page-head", style: "margin-bottom:6px" },
    h("div", {}, h("h2", { style: "margin:0" }, icon("home", "lg"), `SB ${S.broj} · ` + (info ? info.name : caveName(S.broj)), helpBtn("cave")),
      d && d.leaves.length ? h("div", { class: "muted mono" }, d.leaves.map(l => l.relative).join("  ·  ")) : null),
    h("div", { class: "spacer" }),
    h("button", { class: "btn", onclick: () => setTab("fast") }, icon("star"), "Brze radnje"),
    d && d.leaves.length ? h("button", { class: "btn", onclick: () => openTarget({ what: "path", path: d.leaves[0].path }) }, icon("folder"), "Otvori mapu") : null);
  card.append(head);
  if (!d) { card.append(h("div", { class: "loading" }, "Učitavam objekt…")); return card; }
  if (!d.leaves.length) {
    card.append(h("p", { class: "warnline" }, "Ovaj objekt nema mapu SB_" + S.broj + "_… pod !Za digitalizirat. Naredbe koje trebaju samo broj i dalje rade."));
  }
  if (d.leaves.length > 1) card.append(h("p", { class: "warnline" }, `⚠ ${d.leaves.length} mape nose isti broj – datoteke su spojene.`));
  if (d.locks && d.locks.length) card.append(h("p", { class: "warnline" }, "⚠ Otvoreno u Wordu/Excelu: " + d.locks.join(", ") + " – zatvori prije pokretanja koraka koji pišu u tu datoteku."));
  card.append(h("div", { class: "legend" },
    h("span", {}, h("i", { style: "background:var(--ok)" }), "gotovo"),
    h("span", {}, h("i", { style: "background:var(--brand)" }), "sljedeći korak"),
    h("span", {}, h("i", { style: "background:var(--stale)" }), "zastarjelo – ulaz se promijenio, ponovi"),
    h("span", {}, h("i", { style: "background:var(--neutral)" }), "čeka / po potrebi")));
  card.append(workflowView(d.workflow));
  return card;
}

function workflowView(wf) {
  if (!wf) return h("div", { class: "empty" }, "Nema podataka o tijeku.");
  return h("div", { class: "flow" }, ...wf.phases.map(ph => {
    const steps = wf.steps.filter(s => s.phase === ph.id);
    if (!steps.length) return null;
    return h("div", { class: "phase" }, h("h4", {}, ph.label), ...steps.map(flowStep));
  }));
}

function flowStep(st) {
  const meta = STATUS[st.status] || STATUS.unknown;
  const a = st.action ? S.catalog.actions.find(x => x.id === st.action) : null;
  let btn = null;
  if (st.id === "dosje" || st.id === "predaja") {
    const tab = st.id === "dosje" ? "5D" : "6P";
    btn = h("button", { class: "btn small" + (st.current ? " primary" : ""), onclick: () => setTab(tab) }, "Otvori");
  } else if (st.open && !a) {
    btn = h("button", { class: "btn small" + (st.current ? " primary" : ""), title: fileName(st.open),
      onclick: () => openTarget({ what: "path", path: st.open }) }, icon("open"), "Otvori");
  } else if (a && ["todo", "stale", "unknown", "optional"].includes(st.status)) {
    const label = st.status === "stale" ? "Ponovi" : st.status === "unknown" ? "Provjeri" : "Pokreni";
    btn = h("button", { class: "btn small" + (st.current ? " primary" : ""), title: a.title, onclick: () => quickRun(a, st.preset) }, icon("play"), label);
  }
  return h("div", { class: `fstep ${st.status}` + (st.current ? " current" : ""), title: meta.label },
    h("span", { class: "st" }, icon(meta.icon)),
    h("span", { class: "lab" }, st.label, st.current ? h("span", { class: "now-tag" }, "SADA") : null),
    h("span", { class: "tail" }, btn,
      h("button", { class: "stagelink", title: "Otvori karticu " + st.stage, onclick: () => setTab(st.stage) }, st.stage)),
    st.note ? h("span", { class: "note" }, st.note) : null,
    st.warnings && st.warnings.length
      ? h("ul", { class: "warns" }, ...st.warnings.map(w => h("li", {}, w))) : null);
}

// Run an action straight from the workflow with its default options.
function quickRun(a, preset) {
  const vals = {};
  for (const o of a.options) vals[o.flag] = o.default;
  Object.assign(vals, preset || {});
  const files = a.file_kind ? candidates(a.file_kind) : [];
  if (a.file_kind && !files.length) return toast("Nema odgovarajuće datoteke u mapi objekta.", true);
  const ctx = { file: files[0] ? files[0].path : null, query: caveName(S.broj), vals };
  ctx.writes = writesFor(a, vals);
  ctx.cmd = cmdTextFor(a, ctx);
  runAction(a, ctx);
}

// ── ★ Brze radnje: several actions as one job ────────────────────────
// Which workflow step tells whether a recipe step's work already exists.
const STEP_OF_ACTION = {
  "intake-create": "mapa", karta: "karta", "osz-prefill": "osz-prefill",
  "photos-pull": "foto", "photos-process": "foto", "3n-k3c": "3n-k3c",
};

function renderFast() {
  const out = [h("div", { class: "page-head" },
    h("span", { class: "stage-chip" }, icon("star", "xl")),
    h("div", {}, h("h1", {}, "Brze radnje", helpBtn("fast")),
      h("div", { class: "sub" }, "Više koraka za odabrani objekt u jednom potezu – jedan posao u Ispisu, jedna potvrda za sve što piše.")))];
  if (S.broj === null) {
    out.push(h("div", { class: "card note" }, "Odaberi objekt gore desno (Redni broj ili ime). Za novi objekt upiši njegov Redni broj iz SB-a – mapa još ne mora postojati."));
    return out;
  }
  const info = caveInfo();
  out.push(h("p", { class: "muted", style: "margin-top:-6px" }, `Objekt: SB ${S.broj} · ${caveName(S.broj) || "?"}` +
    (info ? ` – mapa ${info.relative}` : " – još nema mapu pod !Za digitalizirat; Novi objekt je napravi.")));
  out.push(h("div", { class: "grid" }, ...S.catalog.recipes.map(recipeCard)));
  return out;
}

function recipeCard(r) {
  const queued = (S.cave && S.cave.queued) ? S.cave.queued.length : 0;
  const skip = new Set();
  const list = h("ol", { class: "recipe" });
  r.steps.forEach((step, index) => {
    const a = S.catalog.actions.find(x => x.id === step.action);
    const inactive = step.when === "queued" && !queued;
    if (inactive) skip.add(index);
    const wf = wfStep(STEP_OF_ACTION[step.action]);
    const done = wf && wf.status === "done" && !["photos-process", "photos-pull"].includes(step.action);
    list.append(h("li", { class: inactive ? "off" : "" },
      h("label", { class: "check" },
        h("input", { type: "checkbox", checked: !inactive, disabled: inactive,
          onchange: e => { e.target.checked ? skip.delete(index) : skip.add(index); } }),
        a ? a.title : step.action),
      writesFor(a, Object.fromEntries(Object.entries(step.options))) ? h("span", { class: "writes-tag" }, "piše") : null,
      done ? h("span", { class: "chip on", title: "već postoji – korak će to prepoznati" }, "✓ postoji") : null,
      inactive ? h("span", { class: "muted" }, "– nema fotografija u redu čekanja") : null,
      step.when === "queued" && queued ? h("span", { class: "chip" }, `📷 ${queued}`) : null,
      step.keep_going ? h("span", { class: "muted", title: "Ako ovaj korak ne uspije, idući se ipak pokreću." }, " ↷") : null));
  });
  const run = h("button", { class: "btn primary" }, icon("star"), "Pokreni sve");
  run.addEventListener("click", () => runRecipe(r, skip));
  return h("div", { class: "card hl" },
    h("h2", {}, icon("star", "lg"), r.title, helpBtn("recipe:" + r.id)), h("p", { class: "help" }, r.help), list,
    h("div", { class: "row", style: "margin-top:10px" }, run,
      h("span", { class: "muted", style: "font-size:12px" }, "↷ = nastavlja i ako taj korak ne uspije")));
}

async function runRecipe(r, skip) {
  const queued = (S.cave && S.cave.queued) ? S.cave.queued.length : 0;
  const chosen = r.steps.map((st, i) => [st, i]).filter(([st, i]) => !skip.has(i) && !(st.when === "queued" && !queued));
  if (!chosen.length) return toast("Nijedan korak nije odabran.", true);
  const writes = chosen.map(([st]) => {
    const a = S.catalog.actions.find(x => x.id === st.action);
    const w = writesFor(a, Object.fromEntries(Object.entries(st.options)));
    return w ? `• ${a.title}: ${w}` : null;
  }).filter(Boolean);
  if (writes.length && !S.noConfirm) {
    const ok = await confirmDialog({ title: `${r.title} – SB ${S.broj}`, text: "Ovi koraci pišu:\n" + writes.join("\n"),
      cmd: chosen.map(([st]) => st.action).join(" → "), okLabel: "Pokreni sve", remember: true });
    if (!ok) return;
    if ($("#confirm-remember").checked) setNoConfirm(true);
  }
  try {
    addJob(await api("recipe", { recipe: r.id, broj: S.broj, skip: [...skip], confirmed: writes.length > 0 }));
  } catch (e) { toast(e.message, true); }
}

// ── folded panels above a stage's steps ─────────────────────────────
// Setting cSurvey up on this computer comes first, so its panel sits at the
// top of 3N and opens by itself while something is missing; folded, its
// chips still say what is done. Dijagnostika is folded the same way, never
// at the end of the page (user, 2026-12-01). 4G's one-time geo download is
// the same kind of panel (4G project 0001, T4).
// [status key, {state: [chip class, text or (status => text), needs attention?]}]
const CS_CHIPS = [   // 3N – tools' csurvey_status.py
  ["local", { ok: ["on", "✓ instaliran"], missing: ["bad", "✗ nije instaliran", true],
              old: ["warn", "↻ starija verzija – kopiraj ponovo", true] }],
  ["settings", { ok: ["on", "✓ postavke"], bad: ["warn", "✗ postavke nisu primijenjene", true] }],
  ["ngen", { da: ["on", "⚡ ubrzan"], ne: ["", "nije ubrzan", true],
             zastarjelo: ["warn", "⚡ ubrzanje zastarjelo", true] }],
];
const GEO_CHIPS = [  // 4G – gui/geo_status.py
  ["extra", { ok: ["on", "✓ geo paket"], missing: ["bad", "✗ geo paket nije instaliran", true] }],
  ["admin", { ok: ["on", "✓ granice"], missing: ["bad", "✗ granice", true] }],
  ["rgi", { ok: ["on", "✓ RGI toponimi"], missing: ["bad", "✗ RGI toponimi", true] }],
  ["dem", { ok: ["on", st => `✓ DMV (${st.dem_tiles} pločica)`],
            none: ["warn", "↓ DMV nije preuzet", true], "no-index": ["bad", "✗ DMV indeks", true] }],
];
// group name -> {kind (remembered open/closed), stage, status endpoint, chips, hint}
const TOP_GROUPS = {
  "cSurvey – instalacija i postavke": { kind: "setup", stage: "3N", status: "csurvey-status",
                                        chips: CS_CHIPS, hint: "– postavi prije prvog nacrta" },
  "Jednokratno – Preuzmi geo podatke": { kind: "geo", stage: "4G", status: "geo-status",
                                         chips: GEO_CHIPS, hint: "– preuzmi prije prve karte" },
  "Dijagnostika": { kind: "diag" },
};

function loadPanelStatus(panel, refresh) {
  S.panelStatus = S.panelStatus || {};
  if (!S.panelStatus[panel.kind]) S.panelStatus[panel.kind] = {};
  api(panel.status + (refresh ? "?refresh=1" : ""))
    .then(d => { S.panelStatus[panel.kind] = d || {}; if (S.tab === panel.stage) render(); })
    .catch(() => {});
}

function panelChips(panel) {
  const st = (S.panelStatus || {})[panel.kind] || {};
  const chips = [];
  let attention = false;
  for (const [key, states] of panel.chips || []) {
    const c = states[st[key]];
    if (!c) continue;
    const text = typeof c[1] === "function" ? c[1](st) : c[1];
    chips.push(h("span", { class: "chip" + (c[0] ? " " + c[0] : "") }, text));
    attention = attention || !!c[2];
  }
  return { chips, attention };
}

function topPanel(group, list) {
  const panel = TOP_GROUPS[group];
  const kind = panel.kind;
  if (panel.status && !((S.panelStatus || {})[kind])) loadPanelStatus(panel, false);
  const { chips, attention } = panelChips(panel);
  const key = "cd.panel." + kind;
  // Open: what the user last chose; with nothing chosen, open only when
  // something needs doing. Something newly needing doing opens it again.
  const saved = recall(key);
  const open = saved === null ? attention : saved === "1" || (attention && recall(key + ".seen") !== "1");
  const det = h("details", { class: "panel" + (attention ? " attention" : "") },
    h("summary", {},
      h("span", { class: "panel-title" }, group),
      chips.length ? h("span", { class: "chips" }, ...chips) : null,
      panel.hint && attention ? h("span", { class: "muted" }, panel.hint) : null),
    h("div", { class: "grid" }, ...list.map(a => actionCard(a))));
  if (open) det.open = true;
  det.addEventListener("toggle", () => {
    store(key, det.open ? "1" : "0");
    store(key + ".seen", attention ? "1" : null);
  });
  return det;
}

// ── stage tabs ───────────────────────────────────────────────────────
// A stage's "?" – its help.js entry, plus how a command card works when the
// tab has any.
function stageHelp(stage) {
  const entry = HELP[stage.label];
  if (!entry) return null;
  const runs = S.catalog.actions.some(x => x.stage === stage.label && x.tool !== "manual");
  return helpBtn(stage.label, runs ? { ...entry, n: [entry.n, HELP_ACTIONS].filter(Boolean).join(" ") } : entry);
}
function renderStage(stage) {
  const out = [h("div", { class: "page-head" },
    h("span", { class: "stage-chip" }, icon(STAGE_ICON[stage.label] || "dot", "xl"), h("span", { class: "lbl" }, stage.label)),
    h("div", {}, h("h1", {}, stage.title, stageHelp(stage)), h("div", { class: "sub" }, stage.subtitle)),
    h("div", { class: "spacer" }),
    h("span", { class: "status-pill" }, stage.status),
    h("button", { class: "btn ghost", onclick: () => setTab("doc:" + stage.readme) }, icon("book"), "README"))];
  for (const note of stage.notes) out.push(h("div", { class: "card note", style: "margin-bottom:14px" }, note));

  if (stage.label === "6P") { out.push(...renderPredaja()); return out; }
  if (stage.label === "2B") { const c = sbCard(); if (c) out.push(h("div", { class: "grid", style: "margin-bottom:14px" }, c)); }
  if (stage.label === "5D") out.push(...renderDossier());
  if (stage.label === "5O") out.push(...renderPeopleOfCave());
  // Setup and diagnostics come first, folded (user, 2026-12-01), in
  // TOP_GROUPS order: setting cSurvey up before anything else.
  const ownActions = S.catalog.actions.filter(a => a.stage === stage.label && !a.step);
  for (const g of Object.keys(TOP_GROUPS)) {
    const list = ownActions.filter(a => a.group === g);
    if (list.length) out.push(topPanel(g, list));
  }
  if (stage.label === "4G") out.push(...renderGeoMap());   // geomap.js
  if (stage.label === "3N") out.push(h("div", { class: "card note", style: "margin-bottom:14px" },
    h("div", { class: "row" }, icon("simboli", "lg"),
      h("span", { style: "flex:1" }, "Koji TopoDroid simbol postaje koji cSurvey znak, boja poligona, veličine znakova – zadano za sve objekte, a za ovaj objekt se može prilagoditi prije KORAKA 1 ili 2."),
      h("button", { class: "btn", onclick: () => setTab("map3n") }, "Mapiranje simbola →"))));
  if (stage.label === "3N") out.push(h("div", { class: "card note", style: "margin-bottom:14px" },
    h("div", { class: "row" }, icon("deklinacija", "lg"),
      h("span", { style: "flex:1" }, "Nacrt u geografskom sjeveru (Ng) umjesto magnetskog (Nm): uključi prije KORAKA 2, a deklinacija se izračuna iz datuma i koordinata ulaza."),
      h("button", { class: "btn", onclick: () => setTab("dekl3n") }, "Deklinacija →"))));
  if (stage.label === "3N") out.push(h("div", { class: "card note", style: "margin-bottom:14px" },
    h("div", { class: "row" }, icon("sastavnica", "lg"),
      h("span", { style: "flex:1" }, "Sastavnica Nacrta za Illustrator (ruta B): na cSurvey ruti slaže se sama u KORAKU 3c, ovaj podkorak treba samo kad se nacrt crta u Illustratoru."),
      h("button", { class: "btn", onclick: () => setTab("4S") }, "Sastavnica (Illustrator) →"))));

  const actions = S.catalog.actions.filter(a => a.stage === stage.label);
  const steps = actions.filter(a => a.step);
  const plain = actions.filter(a => !a.step && !a.group);
  const groups = [...new Set(actions.filter(a => !a.step && a.group).map(a => a.group))];

  if (actions.some(a => a.needs_cave) && S.broj === null) {
    out.push(h("div", { class: "card note", style: "margin-bottom:14px" }, "Neke naredbe ovdje rade na jednom objektu – odaberi ga gore desno."));
  }
  if (steps.length) {
    out.push(h("div", { class: "steps" }, ...steps.map(a => {
      const st = stepState(a);
      return h("div", { class: "step" + (a.tool === "manual" ? " manual" : "") + (st ? ` s-${st.status}` + (st.current ? " s-current" : "") : "") },
        h("div", { class: "step-tag" }, a.step,
          st ? h("span", { class: "state" }, icon((STATUS[st.status] || STATUS.unknown).icon),
            st.current ? "SADA" : (STATUS[st.status] || STATUS.unknown).label) : null),
        a.tool === "manual" ? manualCard(a) : actionCard(a, st));
    })));
  }
  if (plain.length) out.push(h("div", { class: "grid", style: steps.length ? "margin-top:18px" : "" }, ...plain.map(a => actionCard(a))));
  for (const g of groups.filter(g => !TOP_GROUPS[g])) {
    out.push(h("h3", { class: "group-title" }, g));
    out.push(h("div", { class: "grid" }, ...actions.filter(a => !a.step && a.group === g).map(a => actionCard(a))));
  }
  if (stage.label === "4F" && S.cave) {
    if (S.cave.queued && S.cave.queued.length) {
      const pull = S.catalog.actions.find(x => x.id === "photos-pull");
      out.push(h("h3", { class: "group-title" }, `U redu čekanja (…za istražit) – ${S.cave.queued.length}`),
        h("div", { class: "card note", style: "margin-bottom:12px" },
          h("div", { class: "row" }, icon("foto-red", "lg"),
            h("span", { style: "flex:1" }, "Ove fotografije još nisu u mapi objekta. Povlačenje ih premješta tamo (i stvara mapu ako je nema) i miče SB_ prefiks, da ih obrada vidi."),
            pull ? h("button", { class: "btn primary", onclick: () => quickRun(pull, { "--apply": true }) }, icon("play"), "Povuci u mapu objekta") : null)),
        gallery(S.cave.queued));
    }
    if (S.cave.leaves.length) out.push(h("h3", { class: "group-title" }, "Fotografije u mapi objekta"), gallery());
  }
  const kinds = STAGE_FILES[stage.label];
  if (kinds && S.cave && S.cave.leaves.length) out.push(h("h3", { class: "group-title" }, "Datoteke objekta"), filesCard(kinds));
  if (stage.label === "4I" && S.cave && S.cave.karta) out.push(h("h3", { class: "group-title" }, "Isječak ovog objekta"), kartaView(S.cave.karta));
  return out;
}

// Workflow state for a 3N step card; the two manual cSurvey steps borrow the
// state of the step that proves they happened.
function stepState(a) {
  const proxy = { "3n-m1": "3n-k2", "3n-m2": "3n-k3a" }[a.id];
  const st = wfStep(proxy || a.id);
  if (!st) return null;
  if (proxy) return { status: ["done", "stale"].includes(st.status) ? "done" : st.status === "blocked" ? "blocked" : "todo", current: false };
  return st;
}

function kartaView(k) {
  if (!k.exists) return h("div", { class: "empty" }, "Još nema isječka za ovaj objekt – pokreni Isječak karte (gore).");
  const src = `/api/thumb?broj=${S.broj}&w=1600&t=${encodeURIComponent(TOKEN)}&path=${encodeURIComponent(k.path)}`;
  const rec = k.record || {};
  // Georef zapis = id;ime;X;Y;… as georef.hr stores the point.
  const parts = (rec["Georef zapis"] || "").split(";");
  return h("div", { class: "karta" },
    h("div", { class: "card karta-img", onclick: () => lightboxSrc(src, fileName(k.path)) }, h("img", { src, alt: "Isječak karte" })),
    h("div", { class: "card" }, h("h2", {}, icon("karta", "lg"), fileName(k.path)),
      k.record ? h("dl", { class: "kv" },
        h("dt", {}, "Ime objekta"), h("dd", {}, rec["Ime objekta"] || "–"),
        h("dt", {}, "Datum"), h("dd", {}, rec["Datum"] || "–"),
        h("dt", {}, "georef.hr točka"), h("dd", { class: "mono" }, parts[0] || "–"),
        h("dt", {}, "X / Y (HTRS96)"), h("dd", { class: "mono" }, parts.length > 3 ? `${Math.round(+parts[2])} / ${Math.round(+parts[3])}` : "–"),
        h("dt", {}, "Georef zapis"), h("dd", { class: "mono" }, rec["Georef zapis"] || "–"))
        : h("p", { class: "warnline" }, "Nema retka u !georef_zapisi.csv – idući Isječak karte ga popravlja sam."),
      h("div", { class: "row" },
        h("button", { class: "btn", onclick: () => openTarget({ what: "path", path: k.path }) }, icon("open"), "Otvori PNG"),
        h("button", { class: "btn ghost", onclick: () => openTarget({ what: "path", path: k.path, reveal: true }) }, icon("folder"), "Mapa"))));
}

// ── 6P predaja: the archivist's last look, then one click ───────────
// Everything on this page comes from /api/predaja/<broj> (predaja/plan.py);
// the click runs the `deliver-apply` catalog action as a job, pinned to the
// number shown here – if SB has moved on, the delivery refuses.
async function loadPredaja(force) {
  if (S.broj === null) return;
  if (!force && S.predaja && S.predaja.broj === S.broj && (S.predaja.data || S.predaja.loading)) return;
  const broj = S.broj;
  S.predaja = { broj, loading: true };
  render();
  try {
    const data = await api("predaja/" + broj);
    if (S.broj === broj) S.predaja = { broj, data };
  } catch (e) {
    if (S.broj === broj) S.predaja = { broj, error: e.message };
  }
  render();
}

const MOVE_LABEL = { osz: "OSZ", nacrt: "Nacrt", foto: "Foto", leaf: "Mapa" };

function renderPredaja() {
  if (S.broj === null) return [h("div", { class: "card note" }, "Odaberi objekt gore desno.")];
  if (!S.predaja || S.predaja.broj !== S.broj) { loadPredaja(false); return [h("div", { class: "loading" }, "Provjeravam predaju (SB, dosje, mapa objekta)…")]; }
  if (S.predaja.loading) return [h("div", { class: "loading" }, "Provjeravam predaju (SB, dosje, mapa objekta)…")];
  if (S.predaja.error) return [h("div", { class: "card note" }, "Pregled se ne može složiti: " + S.predaja.error, " ",
    h("button", { class: "btn small", onclick: () => loadPredaja(true) }, "Pokušaj ponovno"))];
  const p = S.predaja.data;
  const out = [h("div", { class: "page-head", style: "margin-bottom:10px" },
    h("div", {}, h("h2", { style: "margin:0" }, `SB ${p.serial} · ${p.name || "?"}`),
      h("div", { class: "muted" }, (p.sb_row ? `Excel red ${p.sb_row} · ` : "") + `SB: ${p.sb_mode}`)),
    h("div", { class: "spacer" }),
    h("button", { class: "btn", onclick: () => loadPredaja(true) }, icon("refresh"), "Osvježi pregled"))];
  if (p.state === "delivered") { out.push(...predajaDelivered(p)); return out; }
  out.push(predajaVerdict(p));
  if (p.leaf) {
    out.push(h("h3", { class: "group-title" }, "Za pregled – otvori i provjeri"));
    out.push(predajaMaterial(p));
  }
  if (p.moves.length || p.sb_changes.length) {
    out.push(h("h3", { class: "group-title" }, "Što će potvrda napraviti"));
    out.push(predajaChanges(p));
  }
  out.push(predajaConfirm(p));
  return out;
}

function predajaVerdict(p) {
  const ready = p.ready;
  const seq = p.sequence || {};
  return h("div", { class: "card gate " + (ready ? "ready" : "not") },
    h("div", { class: "verdict" }, h("span", { class: "big" }, icon(ready ? "check" : "lock", "lg")),
      h("div", {}, ready ? (p.state === "resume" ? "SPREMNO – NASTAVAK PREKINUTE PREDAJE" : "SPREMNO ZA PREDAJU") : "NIJE SPREMNO",
        h("div", { class: "muted", style: "font-weight:400;font-size:12.5px" },
          ready ? "Pregledaj materijal ispod; potvrda je na dnu stranice." : "Riješi stavke označene BLOKIRA, pa osvježi pregled."))),
    p.sue ? h("div", { class: "sue-number" },
      h("span", { class: "muted" }, "Katastarski broj SUE"),
      h("span", { class: "num" }, p.sue_text),
      h("span", { class: "muted" }, p.sue_source === "existing" ? "već upisan u SB"
        : `SB max ${seq.max}, ${seq.count} brojeva` + (seq.gaps && seq.gaps.length ? ", niz NIJE uredan" : ", niz bez rupa")
          + (p.sue_source === "override" ? " · zadan ručno" : ""))) : null,
    h("ul", { class: "issues" },
      ...p.blockers.map(m => h("li", {}, h("span", { class: "sev blocker" }, "BLOKIRA"), hrDash(m))),
      ...p.warnings.map(m => h("li", {}, h("span", { class: "sev warning" }, "UPOZORENJE"), hrDash(m)))),
    p.notes.length ? h("ul", { class: "muted", style: "margin:6px 0 0;padding-left:18px" }, ...p.notes.map(n => h("li", {}, hrDash(n)))) : null,
    !p.blockers.length && !p.warnings.length ? h("p", { class: "muted" }, "Nema nalaza.") : null);
}

function openBtns(path, label) {
  return h("div", { class: "row" },
    h("button", { class: "btn small", onclick: () => openTarget({ what: "path", path }) }, icon("open"), label || "Otvori"),
    h("button", { class: "btn small ghost", onclick: () => openTarget({ what: "path", path, reveal: true }) }, icon("folder"), "Mapa"));
}

function predajaMaterial(p) {
  const m = p.material || {};
  const cards = [];
  if (m.nacrt) {
    const st = m.nacrt.stamp || {};
    cards.push(h("div", { class: "card review" },
      h("h2", {}, icon("nacrt", "lg"), "Nacrt"),
      h("div", { class: "preview", onclick: () => lightboxSrc(thumbUrl(m.nacrt, 1600), m.nacrt.name) },
        h("img", { src: thumbUrl(m.nacrt, 800), loading: "lazy", alt: m.nacrt.name })),
      h("div", { class: "mono muted" }, m.nacrt.name, " · ", fmtTime(m.nacrt.modified)),
      st.status === "placeholder" ? h("p", { class: "help" }, `Polje Katastarski broj sada piše 0000 – potvrda upisuje ${p.sue_text || "broj"}.`) : null,
      st.illustrator ? h("p", { class: "help" }, "Illustratorov PDF: u mapi ostaje izvornik za uređivanje, broj ide u kopiju u !!Nacrti.") : null,
      m.nacrt_others ? h("p", { class: "warnline" }, "Još nacrta u mapi: " + m.nacrt_others.join(", ")) : null,
      openBtns(m.nacrt.path, "Otvori PDF")));
  } else cards.push(h("div", { class: "card review" }, h("h2", {}, icon("nacrt", "lg"), "Nacrt"), h("p", { class: "warnline" }, "Nema nacrta u mapi.")));
  if (m.osz) {
    const c = m.osz.check || {};
    cards.push(h("div", { class: "card review" },
      h("h2", {}, icon("osz", "lg"), "Osnovni zapisnik"),
      h("div", { class: "mono muted" }, m.osz.name, " · ", fmtTime(m.osz.modified)),
      c.total ? h("p", {}, `${c.filled}/${c.total} obveznih polja popunjeno (ručni unos)`) : null,
      c.deferred && c.deferred.length ? h("p", { class: "warnline" }, `Još prazno, upisuje 3N KORAK 4 iz nacrta: ${c.deferred.map(g => g.label).join(", ")}`) : null,
      c.missing && c.missing.length ? h("ul", { class: "warns" }, ...c.missing.map(g => h("li", {}, `${g.label} – treba ${g.needed_by.join(", ")}`))) : null,
      h("p", { class: "help" }, `Potvrda upisuje ${p.sue_text || "broj"} u polje Katastarski broj.`),
      openBtns(m.osz.path, "Otvori u Wordu")));
  } else cards.push(h("div", { class: "card review" }, h("h2", {}, icon("osz", "lg"), "Osnovni zapisnik"), h("p", { class: "warnline" }, "Nema OSZ-a u mapi.")));
  const photos = m.photos || [];
  cards.push(h("div", { class: "card review" },
    h("h2", {}, icon("foto", "lg"), `Fotografije ulaza (${photos.length})`),
    photos.length ? h("div", { class: "thumbs" }, ...photos.map(f => h("figure", {},
      h("img", { src: thumbUrl(f, 240), loading: "lazy", alt: f.name, onclick: () => lightboxSrc(thumbUrl(f, 1600), f.name) }),
      h("figcaption", { class: "mono" }, f.name))))
      : h("p", { class: "warnline" }, "Nema obrađenih fotografija (4F)."),
    (m.originals || []).length ? h("p", { class: "muted" }, `+ ${m.originals.length} originala ostaje samo u Arhivi.`) : null,
    (m.queued || []).length ? h("p", { class: "warnline" }, `${m.queued.length} fotografija čeka u redu čekanja.`) : null,
    h("button", { class: "btn small ghost", onclick: () => setTab("4F") }, "Kartica 4F →")));
  if (m.karta) cards.push(h("div", { class: "card review" },
    h("h2", {}, icon("karta", "lg"), "Isječak karte"),
    h("div", { class: "preview", onclick: () => lightboxSrc(thumbUrl(m.karta, 1600), m.karta.name) },
      h("img", { src: thumbUrl(m.karta, 480), loading: "lazy", alt: m.karta.name })),
    openBtns(m.karta.path, "Otvori PNG")));
  if (p.dossier) cards.push(peopleCard(p.dossier));
  if (p.dossier && p.dossier.sb.length) cards.push(h("div", { class: "card review" },
    h("h2", {}, icon("baza", "lg"), "SB red"),
    h("dl", { class: "kv" }, ...p.dossier.sb.flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, hrDash(v))])),
    h("button", { class: "btn small", onclick: () => openTarget({ what: "sb" }) }, icon("open"), "Otvori SB")));
  cards.push(h("div", { class: "card review" },
    h("h2", {}, icon("folder", "lg"), "Mapa objekta"),
    h("div", { class: "mono muted" }, m.leaf_name || ""),
    h("ul", { class: "mono leaf-files" }, ...(m.files || []).map(n => h("li", {}, n))),
    h("p", { class: "help" }, "Cijela mapa ide u !!!Digitalizacija/Arhiva pod novim brojem."),
    h("button", { class: "btn small", onclick: () => openTarget({ what: "path", path: m.leaf }) }, icon("folder"), "Otvori mapu")));
  return h("div", { class: "grid review-grid" }, ...cards);
}

function predajaChanges(p) {
  const tail = path => (path || "").split(/[\\/]/).slice(-2).join("\\");
  return h("div", { class: "grid" },
    p.moves.length ? h("div", { class: "card" }, h("h2", {}, icon("folder", "lg"), "Datoteke"),
      h("table", { class: "files" }, ...p.moves.map(mv => h("tr", {},
        h("td", { class: "kind" }, MOVE_LABEL[mv.kind] || mv.kind),
        h("td", { class: "name" }, fileName(mv.src), h("div", { class: "muted" }, "→ " + tail(mv.dst))),
        h("td", { class: "kind" }, mv.done ? "✓ već" : mv.stamp ? "+ broj" : mv.kind === "leaf" ? "premješta" : "kopija"))))) : null,
    p.sb_changes.length ? h("div", { class: "card" }, h("h2", {}, icon("baza", "lg"), "Upis u SB"),
      h("table", { class: "files" }, ...p.sb_changes.map(c => h("tr", {},
        h("td", { class: "name" }, c.column, h("div", { class: "muted" }, c.why)),
        h("td", { class: "kind" }, c.before === null || c.before === "" ? "(prazno)" : String(c.before)),
        h("td", {}, "→ ", h("b", {}, String(c.after)))))),
      h("p", { class: "help" }, "Preko Excela (COM), uz dnevnu kopiju SB-a prije upisa. Link Nacrt, Link Zapisnik i Godina zadnjeg istraživanja su formule – slijede broj sami.")) : null);
}

function predajaConfirm(p) {
  const action = S.catalog.actions.find(x => x.id === "deliver-apply");
  const check = h("input", { type: "checkbox", disabled: !p.ready });
  const go = h("button", { class: "btn primary big-go", disabled: true }, icon("check"),
    p.sue ? `Potvrđujem – predaj pod brojem ${p.sue_text}` : "Potvrđujem – predaj");
  check.addEventListener("change", () => { go.disabled = !(p.ready && check.checked); });
  go.addEventListener("click", async () => {
    const text = `SB ${p.serial} · ${p.name} dobiva katastarski broj ${p.sue_text}.\n\n`
      + `• u Nacrt i OSZ upisuje se ${p.sue_text}\n`
      + `• SB: ${p.sb_changes.map(c => `${c.column} → ${c.after}`).join(", ") || "bez promjena"}\n`
      + `• ${p.moves.filter(m => m.kind !== "leaf").length} datoteka u arhivske mape, mapa objekta u Arhivu\n\n`
      + "Broj se ne može vratiti jednim klikom (zapis koraka ostaje u runs/predaja).";
    // Always asked, whatever "ne pitaj više" says elsewhere: this is the one
    // step that hands out a number.
    const ok = await confirmDialog({ title: "Predaja u arhivu", text, cmd: `cavedossier deliver ${p.serial} --apply --katastarski-broj ${p.sue}`, okLabel: "Predaj" });
    if (!ok) return;
    try {
      addJob(await api("run", { action: action.id, broj: p.serial, options: { "--katastarski-broj": String(p.sue) }, confirmed: true }));
    } catch (e) { toast(e.message, true); }
  });
  const dry = S.catalog.actions.find(x => x.id === "deliver");
  return h("div", { class: "card confirm-bar" + (p.ready ? " ready" : "") },
    h("label", { class: "check" }, check, " Pregledao/la sam nacrt, zapisnik i fotografije i slažem se s predajom."),
    h("div", { class: "row", style: "margin-top:10px" }, go,
      dry ? h("button", { class: "btn ghost", onclick: () => quickRun(dry) }, icon("terminal"), "Ispis provjere") : null,
      !p.ready ? h("span", { class: "muted" }, "Potvrda se otključava kad nema stavki BLOKIRA.") : null));
}

function predajaDelivered(p) {
  const m = p.material || {};
  const row = (label, item) => h("tr", {}, h("td", { class: "kind" }, label),
    h("td", { class: "name" }, item ? fileName(item.path) : h("span", { class: "warnline" }, "nema u arhivi")),
    h("td", { class: "act" }, item ? h("button", { class: "btn small", onclick: () => openTarget({ what: "path", path: item.path }) }, icon("open"), "Otvori") : null));
  return [h("div", { class: "card gate ready" },
    h("div", { class: "verdict" }, h("span", { class: "big" }, icon("check", "lg")),
      h("div", {}, `PREDANO – katastarski broj ${p.sue_text}`)),
    ...p.notes.map(n => h("p", { class: "muted" }, n)),
    h("table", { class: "files" }, row("Nacrt", m.nacrt), row("OSZ", m.osz),
      ...(m.photos || []).map(f => row("Foto", f)),
      h("tr", {}, h("td", { class: "kind" }, "Mapa"), h("td", { class: "name" }, m.leaf ? fileName(m.leaf) : h("span", { class: "muted" }, "nije u Arhivi")),
        h("td", { class: "act" }, m.leaf ? h("button", { class: "btn small", onclick: () => openTarget({ what: "path", path: m.leaf }) }, icon("folder"), "Otvori") : null))))];
}

// ── 5D dosje + 5O osobe (one /api/dossier call feeds both) ───────────
function dossierState() {
  if (S.broj === null) return { node: h("div", { class: "card note", style: "margin-bottom:14px" }, "Odaberi objekt gore desno.") };
  if (!S.dossier || S.dossier.broj !== S.broj) { loadDossier(false); return { node: h("div", { class: "loading" }, "Učitavam dosje iz SB-a…") }; }
  if (S.dossier.loading) return { node: h("div", { class: "loading" }, "Učitavam dosje iz SB-a…") };
  if (S.dossier.error) return { node: h("div", { class: "card note", style: "margin-bottom:14px" }, "Dosje se ne može složiti: " + S.dossier.error,
    " ", h("button", { class: "btn small", onclick: () => loadDossier(true) }, "Pokušaj ponovno")) };
  return { data: S.dossier.data };
}

function renderDossier() {
  const st = dossierState();
  if (!st.data) return [st.node];
  const d = st.data;
  const out = [h("div", { class: "page-head", style: "margin-bottom:10px" },
    h("div", {}, h("h2", { style: "margin:0" }, d.name),
      h("div", { class: "muted" }, `${d.lifecycle} – ${d.lifecycle_hint}` + (d.excel_row ? ` · Excel red ${d.excel_row}` : ""))),
    h("div", { class: "spacer" }),
    h("button", { class: "btn", onclick: () => loadDossier(true) }, icon("refresh"), "Osvježi dosje"))];
  // 5D judges CroSpeleo only; the katastarski broj SUE is 6P's gate (user, 2026-10-22).
  out.push(h("div", { class: "grid" }, ...[d.gate].map(g => h("div", { class: "card gate " + (g.ready ? "ready" : "not") },
    h("div", { class: "verdict" }, h("span", { class: "big" }, icon(g.ready ? "check" : "lock", "lg")),
      h("div", {}, `Prag ${g.label}`, h("div", { class: "muted", style: "font-weight:400;font-size:12.5px" },
        g.ready ? "SPREMAN" : "NIJE SPREMAN"))),
    h("ul", { class: "issues" },
      ...g.blockers.map(m => h("li", {}, h("span", { class: "sev blocker" }, "BLOKIRA"), m)),
      ...g.warnings.map(m => h("li", {}, h("span", { class: "sev warning" }, "UPOZORENJE"), m))),
    // Unchecked rules wait on a source nobody has gathered yet; they are the
    // long tail, so they fold away and the real findings lead.
    g.unchecked.length ? h("details", {}, h("summary", { class: "muted" },
      `Još neprovjereno: ${g.unchecked.length} pravila (izvor nije prikupljen)`),
      h("ul", { class: "issues" }, ...g.unchecked.map(u => h("li", {},
        h("span", { class: "sev unchecked" }, u.severity === "blocker" ? "BLOKIRA AKO NEDOSTAJE" : "UPOZORENJE"),
        `${u.label} – treba ${u.source_label}`)))) : null,
    !g.blockers.length && !g.warnings.length && !g.unchecked.length ? h("p", { class: "muted" }, "Nema nalaza.") : null)),
    h("div", { class: "card note" }, "Katastarski broj SUE ima svoj prag – pregled arhivara na kartici 6P (izjave ga ne priječe).",
      " ", h("button", { class: "btn small", onclick: () => setTab("6P") }, "Predaja →"))));
  out.push(h("div", { class: "grid", style: "margin-top:14px" },
    h("div", { class: "card" }, h("h2", {}, icon("dosje", "lg"), "Izvori", helpBtn("dosje-sources")),
      h("div", { class: "chips" }, ...d.sources.map(s => h("span", { class: "chip" + (s.gathered ? " on" : ""), title: s.gathered ? "prikupljeno" : "još nije prikupljeno" }, (s.gathered ? "✓ " : "· ") + s.label))),
      d.survey ? h("dl", { class: "kv", style: "margin-top:10px" },
        h("dt", {}, "Duljina / dubina"), h("dd", {}, `${d.survey.length_m ?? "–"} / ${d.survey.depth_m ?? "–"} m`)) : null,
      d.files.length ? h("ul", { class: "muted mono" }, ...d.files.map(f => h("li", {}, f))) : null),
    peopleCard(d),
    d.sb.length ? h("div", { class: "card" }, h("h2", {}, icon("baza", "lg"), "SB red", helpBtn("dosje-sb")),
      h("dl", { class: "kv" }, ...d.sb.flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, v)]))) : null));
  out.push(h("h3", { class: "group-title" }, "Naredbe"));
  return out;
}

function peopleCard(d) {
  const mark = { ok: "✓", scope: "~", missing: "✗", unknown: "?" };
  const tip = { ok: "izjava pokriva ovaj objekt", scope: "izjava postoji, ali ne pokriva ovaj objekt",
    missing: "nema izjave", unknown: "nije u registru osoba" };
  return h("div", { class: "card" }, h("h2", {}, icon("osobe", "lg"), "Osobe · izjave", helpBtn("osobe")),
    d.people.length ? h("table", { class: "files" }, ...d.people.map(p => h("tr", { title: tip[p.status] },
      h("td", { class: "pstat " + p.status }, mark[p.status] || "?"),
      h("td", { class: "name" }, p.name), h("td", { class: "kind" }, p.roles.join(", ")),
      h("td", { class: "kind" }, p.files.join(", ") || "nema izjave"))))
      : h("p", { class: "muted" }, "SB red ne navodi autore kojima treba izjava."));
}

function renderPeopleOfCave() {
  const st = dossierState();
  if (!st.data) return [st.node];
  return [h("div", { class: "grid", style: "margin-bottom:14px" }, peopleCard(st.data))];
}

// ── registar udruga (0P core/societies.py) ───────────────────────────
// The same fold as normalize_lookup_key: diacritics, case and punctuation
// out, so "sv jakov" finds "SS PD Sv. Jakov" and "SO Sv. Jakov Bitelić".
// \p{L} keeps đ, which NFKD does not decompose (Python keeps it too).
const foldKey = t => (t || "").normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");

function renderSocieties() {
  const head = h("div", { class: "page-head" },
    h("span", { class: "stage-chip" }, icon("udruge", "xl"), h("span", { class: "lbl" }, "0P")),
    h("div", {}, h("h1", {}, "Udruge", helpBtn("udruge")),
      h("div", { class: "sub" }, "Registar udruga – CroSpeleo nazivi, kratice i drugi zapisi koje alati prepoznaju")),
    h("div", { class: "spacer" }),
    h("button", { class: "btn ghost", onclick: () => setTab("doc:stages/0P-platform/README.md") }, icon("book"), "README"));
  if (!S.societies) {
    api("societies").then(d => { S.societies = d; if (S.tab === "udruge") render(); })
      .catch(e => { S.societies = { error: e.message }; if (S.tab === "udruge") render(); });
    return [head, h("div", { class: "loading" }, "Učitavam registar udruga…")];
  }
  if (S.societies.error) return [head, h("div", { class: "card note" }, "Registar se ne može učitati: " + S.societies.error)];
  const rows = S.societies.societies;
  const ui = S.societiesUi || (S.societiesUi = { query: "", all: false });
  const tbody = h("tbody");
  const count = h("span", { class: "muted" });
  const fill = () => {
    const q = foldKey(ui.query);
    const shown = rows.filter(r => (ui.all || r.curated || q) && (!q || r.search.includes(q)));
    count.textContent = `${shown.length} od ${rows.length}`;
    tbody.replaceChildren(...shown.map(r => h("tr", { class: r.curated ? "" : "auto" },
      h("td", { class: "short" }, r.short),
      h("td", { class: "name" }, r.name, r.place ? h("div", { class: "muted" }, r.place) : null),
      h("td", {}, r.canonical ? r.canonical : h("span", { class: "muted", title: "HPS popis; CroSpeleo ovu udrugu ne vodi" }, "samo HPS popis"),
        r.uses ? h("div", { class: "muted" }, `${r.uses}× u CroSpeleo izvozu`) : null),
      h("td", { class: "aliases" }, r.aliases.length ? r.aliases.join(" · ") : h("span", { class: "muted" }, "–")),
      h("td", { class: "kind" }, r.plaque.join(", ")))));
    if (!shown.length) tbody.append(h("tr", {}, h("td", { colspan: 5, class: "muted" }, "Ništa ne odgovara – registar ne pogađa, traži točan zapis.")));
  };
  const search = h("input", { type: "search", class: "soc-search", placeholder: "Traži: SKOL, Sv. Jakov, Bitelić, 051…", value: ui.query,
    oninput: e => { ui.query = e.target.value; fill(); } });
  const all = h("label", { class: "check" },
    h("input", { type: "checkbox", checked: ui.all, onchange: e => { ui.all = e.target.checked; fill(); } }),
    "i sve ostale CroSpeleo organizacije");
  fill();
  // into the box on arrival, but never away from something else being typed in
  setTimeout(() => { const a = document.activeElement; if (!a || a === document.body || a.classList.contains("soc-search")) search.focus(); }, 0);
  const conflicts = Object.entries(S.societies.conflicts || {});
  return [head,   // filtered below: replaceChildren would print a null as text
    h("div", { class: "card note", style: "margin-bottom:14px" },
      "Popis udruga i nazive daje CroSpeleo; kratice i druge zapise vodi ", h("code", {}, "societies.json"),
      ". Sastavnica u Istražili piše naziv kako je zapisan, a kraticu samo kad puni naziv ne stane. ",
      "Dodavanje ili ispravak: README (gumb gore desno)."),
    conflicts.length ? h("div", { class: "card note warnline", style: "margin-bottom:14px" },
      "Isti zapis traže dvije udruge: ", conflicts.map(([k, v]) => `${k} (${v.join(" / ")})`).join("; ")) : null,
    h("div", { class: "card" },
      h("div", { class: "row soc-bar" }, search, all, h("span", { class: "spacer" }), count),
      h("table", { class: "files societies" },
        h("thead", {}, h("tr", {}, ...["Kratko", "Naziv", "CroSpeleo naziv", "Drugi zapisi", "Pločice"].map(t => h("th", {}, t)))),
        tbody))].filter(Boolean);
}

// ── documentation viewer ─────────────────────────────────────────────
function renderDoc(path) {
  const doc = S.docs[path];
  if (!doc) {
    S.docs[path] = { loading: true };
    api("doc?path=" + encodeURIComponent(path))
      .then(d => { S.docs[path] = d; }).catch(e => { S.docs[path] = { error: e.message }; })
      .finally(() => { if (S.tab === "doc:" + path) render(); });
    return [h("div", { class: "loading" }, "Učitavam " + path + "…")];
  }
  if (doc.loading) return [h("div", { class: "loading" }, "Učitavam " + path + "…")];
  if (doc.error) return [h("div", { class: "card note" }, doc.error)];
  const head = h("div", { class: "page-head" },
    h("span", { class: "stage-chip" }, icon("book", "xl")),
    h("div", {}, h("h1", {}, fileName(path)), h("div", { class: "sub mono" }, path)),
    h("div", { class: "spacer" }),
    h("button", { class: "btn ghost", onclick: () => { delete S.docs[path]; render(); } }, icon("refresh"), "Ponovno učitaj"),
    h("button", { class: "btn", onclick: () => openTarget({ what: "readme", path }) }, icon("open"), "Otvori u editoru"));
  const body = h("article", { class: "card md" });
  body.append(...markdown(hrDash(doc.text), path));
  return [head, body];
}

// A small Markdown renderer: headings (with GitHub-style ids), paragraphs,
// lists, fenced code, tables, quotes, rules and inline code/bold/italic/links.
// Built with DOM nodes, never innerHTML, so a doc can't inject markup.
function slug(text) {
  return text.trim().toLowerCase().replace(/[^\p{L}\p{N}\s_-]/gu, "").replace(/\s/g, "-");
}
function inline(text, base) {
  const out = [];
  const re = /(`[^`]+`)|(\*\*[^*]+\*\*)|(\*[^*\s][^*]*\*)|(\[([^\]]+)\]\(([^)\s]+)\))|(<a name="[^"]*"><\/a>)|(<\/?(?:sub|br)\s*\/?>)/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index));
    if (m[1]) out.push(h("code", {}, m[1].slice(1, -1)));
    else if (m[2]) out.push(h("strong", {}, ...inline(m[2].slice(2, -2), base)));
    else if (m[3]) out.push(h("em", {}, ...inline(m[3].slice(1, -1), base)));
    else if (m[4]) out.push(docLink(m[5], m[6], base));
    last = re.lastIndex;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}
function resolvePath(base, rel) {
  const parts = base.split("/").slice(0, -1);
  for (const seg of rel.split("/")) {
    if (seg === "..") parts.pop(); else if (seg && seg !== ".") parts.push(seg);
  }
  return parts.join("/");
}
function docLink(label, href, base) {
  const a = h("a", { href: href }, ...inline(label, base));
  if (/^https?:/i.test(href)) { a.target = "_blank"; a.rel = "noopener"; return a; }
  a.addEventListener("click", e => {
    e.preventDefault();
    const [file, hash] = href.split("#");
    if (!file) return scrollToId(hash);
    const target = resolvePath(base, decodeURIComponent(file));
    if (/\.md$/i.test(target)) { setTab("doc:" + target); if (hash) setTimeout(() => scrollToId(hash), 400); }
    else openTarget({ what: "readme", path: target });
  });
  return a;
}
function scrollToId(id) {
  const el = document.getElementById(decodeURIComponent(id || ""));
  if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
}
function markdown(text, base) {
  const lines = text.replace(/\r/g, "").split("\n");
  const out = [];
  let i = 0;
  const isTable = l => /^\s*\|.*\|\s*$/.test(l);
  const isItem = l => /^\s*([-*]|\d+\.)\s/.test(l);
  const cells = l => l.trim().replace(/^\||\|$/g, "").split("|").map(c => c.trim());
  while (i < lines.length) {
    const line = lines[i];
    if (/^```/.test(line)) {
      const buf = [];
      for (i++; i < lines.length && !/^```/.test(lines[i]); i++) buf.push(lines[i]);
      i++;
      out.push(h("pre", { class: "cmd" }, buf.join("\n")));
    } else if (/^#{1,6}\s/.test(line)) {
      const level = line.match(/^#+/)[0].length;
      const txt = line.replace(/^#+\s*/, "");
      const plain = txt.replace(/\[([^\]]*)\]\([^)]*\)/g, "$1").replace(/[`*]/g, "");
      out.push(h("h" + Math.min(level + 1, 6), { id: slug(plain) }, ...inline(txt, base)));
      i++;
    } else if (/^\s*(---|\*\*\*)\s*$/.test(line)) {
      out.push(h("hr", {})); i++;
    } else if (isTable(line) && i + 1 < lines.length && /^\s*\|[\s:|-]+\|\s*$/.test(lines[i + 1])) {
      const head = cells(line);
      const rows = [];
      for (i += 2; i < lines.length && isTable(lines[i]); i++) rows.push(cells(lines[i]));
      out.push(h("div", { class: "md-table" }, h("table", { class: "files" },
        h("thead", {}, h("tr", {}, ...head.map(c => h("th", {}, ...inline(c, base))))),
        h("tbody", {}, ...rows.map(r => h("tr", {}, ...r.map(c => h("td", {}, ...inline(c, base)))))))));
    } else if (isItem(line)) {
      const list = h(/^\s*\d+\./.test(line) ? "ol" : "ul", {});
      while (i < lines.length && isItem(lines[i])) {
        let item = lines[i].replace(/^\s*([-*]|\d+\.)\s+/, "");
        for (i++; i < lines.length && /^\s{2,}\S/.test(lines[i]) && !isItem(lines[i]); i++) item += " " + lines[i].trim();
        list.append(h("li", {}, ...inline(item, base)));
      }
      out.push(list);
    } else if (/^>\s?/.test(line)) {
      const buf = [];
      for (; i < lines.length && /^>\s?/.test(lines[i]); i++) buf.push(lines[i].replace(/^>\s?/, ""));
      out.push(h("blockquote", {}, ...inline(buf.join(" "), base)));
    } else if (!line.trim()) {
      i++;
    } else {
      const buf = [];
      for (; i < lines.length && lines[i].trim() && !/^(#{1,6}\s|```|>)/.test(lines[i]) && !isItem(lines[i]) && !isTable(lines[i]); i++) buf.push(lines[i].trim());
      if (!buf.length) { buf.push(line); i++; }
      out.push(h("p", {}, ...inline(buf.join(" "), base)));
    }
  }
  return out;
}

// ── 4F gallery ───────────────────────────────────────────────────────
function thumbUrl(f, w) {
  return `/api/thumb?broj=${S.broj}&w=${w}&t=${encodeURIComponent(TOKEN)}&path=${encodeURIComponent(f.path)}`;
}

function gallery(list) {
  if (list) return h("div", { class: "gallery" }, ...list.map(photoCard));
  const photos = S.cave.files.filter(f => PHOTO_KINDS.has(f.kind))
    .sort((a, b) => (a.kind === b.kind ? a.name.localeCompare(b.name) : a.kind === "photo_processed" ? -1 : 1));
  if (!photos.length) return h("div", { class: "empty" }, "U mapi objekta nema fotografija. Ubaci ih ili ih povuci iz reda čekanja (gore).");
  return h("div", { class: "gallery" }, ...photos.map(photoCard));
}

const PHOTO_BADGE = { photo_processed: ["done", "obrađena"], photo: ["orig", "original"], queued: ["queued", "u redu čekanja"] };
function photoCard(f) {
  const [cls, label] = PHOTO_BADGE[f.kind] || ["orig", f.kind];
  return h("div", { class: "card photo" },
    h("div", { class: "img", onclick: () => lightbox(f) },
      /\.heic$/i.test(f.name) ? h("span", { class: "muted" }, "HEIC – nema pregleda")
        : h("img", { src: thumbUrl(f, 480), loading: "lazy", alt: f.name })),
    h("div", { class: "meta" },
      h("span", { class: "k " + cls }, label),
      f.relative, h("div", { class: "muted" }, `${fmtSize(f.size)} · ${fmtTime(f.modified)}`)),
    h("div", { class: "acts" },
      h("button", { class: "btn small", onclick: () => openTarget({ what: "path", path: f.path }) }, icon("open"), "Otvori"),
      h("button", { class: "btn small ghost", onclick: () => openTarget({ what: "path", path: f.path, reveal: true }) }, icon("folder"), "Mapa"),
      h("button", { class: "btn small danger", onclick: () => deletePhoto(f) }, icon("trash"), "Obriši")));
}

function lightbox(f) {
  if (/\.heic$/i.test(f.name)) return openTarget({ what: "path", path: f.path });
  lightboxSrc(thumbUrl(f, 1600), f.relative);
}
function lightboxSrc(src, caption) {
  $("#lightbox-img").src = src;
  $("#lightbox-cap").textContent = caption;
  const dlg = $("#lightbox");
  dlg.showModal();
  dlg.onclick = () => dlg.close();
}

async function deletePhoto(f) {
  const ok = await confirmDialog({
    title: "Obriši fotografiju",
    text: "Datoteka ide u koš: s Drivea u Google Drive smeće (30 dana), s lokalnog diska u Koš za smeće. Odande se može vratiti.",
    cmd: f.relative, okLabel: "Obriši", remember: false,
  });
  if (!ok) return;
  try {
    await api("delete", { broj: S.broj, path: f.path, confirmed: true });
    toast("Obrisano: " + f.name);
    loadCave();
  } catch (e) { toast(e.message, true); }
}

// ── action cards ─────────────────────────────────────────────────────
function candidates(kind) {
  if (!S.cave) return [];
  const kinds = FILE_KINDS[kind] || [];
  return S.cave.files.filter(f => kinds.includes(f.kind)).sort((a, b) => b.modified - a.modified);
}

function manualCard(a) {
  const files = candidates(a.file_kind);
  const newest = files[0];
  return h("div", { class: "card" },
    h("h3", {}, a.title), h("p", { class: "help" }, a.manual),
    h("div", { class: "row" },
      h("button", { class: "btn", disabled: !newest, title: newest ? newest.path : "",
        onclick: () => openTarget({ what: "csurvey", path: newest.path }) },
        icon("nacrt"), newest ? "Otvori " + newest.name + " u cSurveyu" : "Nema datoteke za ovaj korak"),
      S.cave && S.cave.leaves.length ? h("button", { class: "btn ghost", onclick: () => openTarget({ what: "path", path: S.cave.leaves[0].path }) }, icon("folder"), "Mapa objekta") : null));
}

function quote(a) { return a === "" || /\s/.test(a) ? `"${a}"` : a; }

function argsFor(a, ctx) {
  const args = [];
  for (const t of a.args) {
    args.push(t.replace("{broj}", S.broj ?? "<broj>").replace("{file}", ctx.file || "<datoteka>").replace("{query}", ctx.query || "<ime>"));
  }
  for (const o of a.options) {
    const v = ctx.vals[o.flag];
    if (o.kind === "flag") { if (v) args.push(o.flag); }
    else if (v !== "" && v !== null && v !== undefined && v !== false) args.push(o.flag, String(v));
  }
  return args;
}
function writesFor(a, vals) {
  const ticked = a.options.filter(o => o.kind === "flag" && vals[o.flag]);
  if (a.writes && !ticked.some(o => o.safe)) return a.writes;
  if (a.unsafe_writes && ticked.some(o => o.unsafe)) return a.unsafe_writes;
  return null;
}
const cmdTextFor = (a, ctx) => (a.tool === "cli" ? "cavedossier " : `python $T\\${a.tool} `) + argsFor(a, ctx).map(quote).join(" ");

function actionCard(a, st) {
  const card = h("div", { class: "card" });
  const ctx = { vals: {}, file: null, query: caveName(S.broj) };
  for (const o of a.options) ctx.vals[o.flag] = o.default;

  const preview = h("code", { class: "cmd" });
  const runBtn = h("button", { class: "btn primary" }, "Pokreni");
  const inputs = {};
  const sheets = a.preview === "layouts" ? layoutPicker(ctx, inputs, () => refresh()) : null;
  const writesTag = h("span", { class: "writes-tag" });

  const missing = () => {
    if (a.args.some(t => t.includes("{broj}") || t.includes("{file}")) && S.broj === null) return "Odaberi objekt.";
    if (a.file_kind && !ctx.file) return "Nema odgovarajuće datoteke u mapi objekta.";
    if (a.args.some(t => t.includes("{query}")) && !(ctx.query || "").trim()) return "Upiši ime objekta.";
    return null;
  };
  const refresh = () => {
    preview.textContent = cmdTextFor(a, ctx);
    const w = writesFor(a, ctx.vals);
    writesTag.textContent = w ? "piše" : "";
    writesTag.style.display = w ? "" : "none";
    writesTag.title = w || "";
    runBtn.className = "btn " + (w ? "warn" : "primary");
    runBtn.replaceChildren(icon("play"), st && st.status === "stale" ? "Ponovi" : w && !S.noConfirm ? "Pokreni…" : "Pokreni");
    const m = missing();
    runBtn.disabled = !!m;
    runBtn.title = m || "";
  };

  card.append(h("div", { class: "action-head" }, h("h3", {}, a.title), writesTag));
  if (st && st.note) card.append(h("p", { class: st.status === "stale" ? "warnline" : "help", style: "margin:4px 0" }, st.note));
  if (a.help) card.append(h("p", { class: "help" }, a.help));

  if (a.file_kind) {
    const files = candidates(a.file_kind);
    ctx.file = files[0] ? files[0].path : null;
    const sel = h("select", { onchange: e => { ctx.file = e.target.value; refresh(); if (sheets) sheets.load(); } },
      ...files.map(f => h("option", { value: f.path }, `${f.relative}  ·  ${fmtTime(f.modified)}`)));
    const openBtn = h("button", { class: "btn small ghost", title: "Otvori odabranu datoteku u cSurveyu",
      onclick: () => ctx.file && openTarget({ what: "csurvey", path: ctx.file }) }, icon("nacrt"), "cSurvey");
    card.append(h("label", { class: "field" }, h("span", {}, "Datoteka"),
      files.length ? h("div", { class: "cmd-row" }, sel, openBtn)
        : h("span", { class: "muted" }, S.broj === null ? "– odaberi objekt –" : "– nema datoteke za ovaj korak u mapi objekta –")));
  }
  if (a.args.some(t => t.includes("{query}"))) {
    card.append(h("label", { class: "field" }, h("span", {}, "Objekt (ime, SUE broj ili broj pločice)"),
      h("input", { type: "text", value: ctx.query, oninput: e => { ctx.query = e.target.value; refresh(); } })));
  }
  if (a.options.length) {
    const opts = h("div", { class: "opts" });
    for (const o of a.options) {
      if (o.kind === "flag") {
        opts.append(h("label", { class: "check", title: o.help || o.flag },
          h("input", { type: "checkbox", checked: !!o.default, onchange: e => { ctx.vals[o.flag] = e.target.checked; refresh(); } }), o.label));
      } else if (o.kind === "choice") {
        opts.append(h("label", { class: "opt-inline", title: o.help || o.flag }, o.label,
          h("select", { onchange: e => { ctx.vals[o.flag] = e.target.value; refresh(); } },
            ...o.choices.map(c => h("option", { value: c, selected: c === o.default }, c)))));
      } else {
        inputs[o.flag] = h("input", { type: o.kind === "int" ? "number" : "text", value: o.default || "",
          style: o.kind === "text" ? "width:160px" : "",
          oninput: e => { ctx.vals[o.flag] = e.target.value; refresh(); if (sheets) sheets.mark(); } });
        opts.append(h("label", { class: "opt-inline", title: o.help || o.flag }, o.label, inputs[o.flag]));
      }
    }
    card.append(opts);
  }
  if (sheets) { card.append(sheets.el); sheets.load(); }
  if (a.id === "3n-k2") { const tp = themePicker(); if (tp) card.append(tp); }   // mapping.js
  const copyBtn = h("button", { class: "btn small ghost", title: "Kopiraj naredbu za terminal",
    onclick: () => copy(cmdTextFor(a, ctx)) }, icon("copy"), "Kopiraj");
  card.append(h("div", { class: "cmd-row" }, preview, copyBtn));
  runBtn.addEventListener("click", () => runAction(a, { ...ctx, writes: writesFor(a, ctx.vals), cmd: cmdTextFor(a, ctx) }));
  card.append(h("div", { class: "row", style: "margin-top:8px" }, runBtn));
  refresh();
  return card;
}

// KORAK 3a: the layout menu nacrt_finish.py would print, drawn as A4 sheets
// (GET /api/layouts runs it with --layouts-json, writing nothing). A click puts
// the sheet's number into --layout, so the run takes it without asking.
function layoutPicker(ctx, inputs, changed) {
  const el = h("div", { class: "sheets" });
  let token = 0, data = null;
  const svgEl = (tag, attrs) => {
    const node = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    return node;
  };
  const chosen = () => Number(ctx.vals["--layout"]) || 1;
  const mark = () => {
    for (const tile of el.querySelectorAll(".sheet")) tile.classList.toggle("on", Number(tile.dataset.n) === chosen());
  };
  const pick = n => {
    ctx.vals["--layout"] = String(n);
    if (inputs["--layout"]) inputs["--layout"].value = n;
    mark();
    changed();
  };
  const design = (svg, name, box) => {
    const d = data.designs[name];
    svg.append(svgEl("rect", { class: "sheet-box", x: box.x, y: box.y, width: box.width, height: box.height }));
    if (d && d.size_m[0] > 0 && d.size_m[1] > 0) {
      const sx = box.width / d.size_m[0], sy = box.height / d.size_m[1];
      for (const line of d.lines) {
        svg.append(svgEl("polyline", { class: "sheet-wall",
          points: line.map(([x, y]) => `${(box.x + x * sx).toFixed(1)},${(box.y + y * sy).toFixed(1)}`).join(" ") }));
      }
    }
    const label = svgEl("text", { class: "sheet-label", x: box.x + 2, y: box.y + 9 });
    label.textContent = `${name === "plan" ? "tlocrt" : "profil"} 1:${box.scale}`;
    svg.append(label);
  };
  const tile = l => {
    const [w, hgt] = data.page_mm, t = data.title_block_mm;
    const svg = svgEl("svg", { viewBox: `0 0 ${w} ${hgt}`, class: "sheet-page", role: "img",
      "aria-label": `Raspored ${l.n}: ${l.note}` });
    svg.append(svgEl("rect", { class: "sheet-paper", x: 0, y: 0, width: w, height: hgt }));
    svg.append(svgEl("rect", { class: "sheet-block", x: t.x, y: t.y, width: t.width, height: t.height }));
    design(svg, "profile", l.profile);
    design(svg, "plan", l.plan);
    return h("button", { class: "sheet", type: "button", "data-n": l.n, title: l.note, onclick: () => pick(l.n) },
      svg, h("span", { class: "sheet-cap" }, h("b", {}, `${l.n})`), ` ${l.mjerilo}`, l.proposal ? h("span", { class: "sheet-tag" }, "prijedlog") : null));
  };
  const load = async () => {
    const mine = ++token;
    data = null;
    if (!ctx.file || S.broj === null) { el.replaceChildren(); return; }
    el.replaceChildren(h("p", { class: "help" }, "Računam rasporede…"));
    try {
      const got = await api(`layouts?broj=${S.broj}&path=${encodeURIComponent(ctx.file)}`);
      if (mine !== token) return;
      data = got;
      const head = h("div", { class: "sheets-head" }, h("span", {}, "Raspored na stranici"),
        h("span", { class: "muted" }, "klikni list – broj ide u --layout"));
      if (!got.layouts.length) {
        el.replaceChildren(head, h("p", { class: "warnline" }, `Ništa ne stane ni u 1:500 (${got.no_fit_reason}) – ispis ide na „fit to page”.`));
        return;
      }
      const notes = got.warnings.length
        ? h("ul", { class: "sheet-warn" }, ...got.warnings.map(w => h("li", {}, w))) : null;
      el.replaceChildren(head, h("div", { class: "sheet-row" }, ...got.layouts.map(tile)), notes);
      // A new file is a new menu: start from its proposal, so the run takes
      // the sheet that is highlighted instead of stopping to ask.
      pick(1);
    } catch (e) {
      if (mine === token) el.replaceChildren(h("p", { class: "warnline" }, "Raspored: " + e.message));
    }
  };
  return { el, load, mark };
}

function filesCard(kinds) {
  const files = S.cave.files.filter(f => kinds.includes(f.kind)).sort((a, b) => b.modified - a.modified);
  if (!files.length) return h("div", { class: "empty" }, "Još nema datoteka ove faze u mapi objekta.");
  return h("div", { class: "card" }, h("table", { class: "files" }, ...files.map(f => h("tr", {},
    h("td", { class: "kind" }, KIND_LABEL[f.kind] || f.kind),
    h("td", { class: "name" }, f.relative),
    h("td", { class: "kind" }, fmtTime(f.modified)),
    h("td", { class: "kind" }, fmtSize(f.size)),
    h("td", { class: "act" },
      SURVEY_KINDS.has(f.kind) ? h("button", { class: "btn small", onclick: () => openTarget({ what: "csurvey", path: f.path }) }, "cSurvey") : null, " ",
      h("button", { class: "btn small", onclick: () => openTarget({ what: "path", path: f.path }) }, "Otvori"), " ",
      h("button", { class: "btn small ghost", onclick: () => openTarget({ what: "path", path: f.path, reveal: true }) }, "Mapa"))))));
}

async function copy(text) {
  try { await navigator.clipboard.writeText(text); toast("Kopirano."); }
  catch (_) { toast("Kopiranje nije uspjelo.", true); }
}

// ── running ──────────────────────────────────────────────────────────
function confirmDialog({ title, text, cmd, okLabel, remember }) {
  const dlg = $("#confirm");
  $("#confirm-title").textContent = title;
  $("#confirm-text").textContent = text;
  $("#confirm-cmd").textContent = cmd || "";
  $("#confirm-ok").textContent = okLabel || "Pokreni";
  $("#confirm-remember").checked = false;
  $("#confirm-remember-row").style.display = remember ? "" : "none";
  return new Promise(resolve => {
    dlg.addEventListener("close", () => resolve(dlg.returnValue === "ok"), { once: true });
    dlg.returnValue = "";
    dlg.showModal();
  });
}

// ── server lifetime ──────────────────────────────────────────────────
// The prod launcher starts the server without a window and it stops itself
// ~10 min after the last page goes quiet; this ping is how an open page says
// it is still here (every API call counts, the ping covers an idle page).
function showStopped() {
  $("#stopped").hidden = false;
  document.body.classList.add("is-stopped");
}

function heartbeat() {
  setInterval(() => {
    if (!$("#stopped").hidden) return;
    api("ping", {}).catch(e => { if (e.status === undefined || e.status >= 500) showStopped(); });
  }, 60000);
}

async function quitServer() {
  const busy = [...S.jobs.values()].some(j => j.running);
  const ok = await confirmDialog({
    title: "Zatvori nadzornu ploču",
    text: busy ? "Jedan posao još traje i bit će prekinut. Zatvoriti svejedno?"
               : "Zaustavlja nadzornu ploču na ovom računalu. Ponovno je pokreni s SurveyScraper5.bat.",
    okLabel: "Zatvori",
  });
  if (!ok) return;
  try {
    await api("shutdown", { force: busy });
    showStopped();
  } catch (e) { toast(e.message, true); }
}

async function runAction(a, ctx) {
  if (ctx.writes && !S.noConfirm) {
    const ok = await confirmDialog({ title: a.title, text: "Ova radnja " + ctx.writes + ".", cmd: ctx.cmd, okLabel: "Pokreni", remember: true });
    if (!ok) return;
    if ($("#confirm-remember").checked) setNoConfirm(true);
  }
  try {
    const job = await api("run", {
      action: a.id, broj: S.broj, file: ctx.file, query: ctx.query, options: { ...ctx.vals }, confirmed: !!ctx.writes,
    });
    addJob(job);
  } catch (e) { toast(e.message, true); }
}

function addJob(job) {
  S.jobs.set(job.id, { ...job });
  S.activeJob = job.id;
  openConsole();
  renderJobs();
  poll();
}

async function poll() {
  if (S.polling) return;
  S.polling = true;
  try {
    while ([...S.jobs.values()].some(j => j.running)) {
      for (const j of S.jobs.values()) {
        if (!j.running) continue;
        try {
          const upd = await api(`job/${j.id}?since=${j.offset}`);
          j.text += upd.text; j.offset = upd.offset;
          const finished = !upd.running && j.running;
          Object.assign(j, { running: upd.running, returncode: upd.returncode, log: upd.log });
          if (finished) onJobDone(j);
        } catch (_) { j.running = false; }
      }
      renderJobs();
      await new Promise(r => setTimeout(r, 400));
    }
  } finally { S.polling = false; }
}

function onJobDone(j) {
  // A setup button may have changed what a panel's chips say.
  for (const panel of Object.values(TOP_GROUPS))
    if (panel.status && (S.panelStatus || {})[panel.kind]) loadPanelStatus(panel, true);
  toast(`${j.title}: ${j.returncode === 0 || j.returncode === 1 ? "gotovo" : "završilo s kodom " + j.returncode}`, ![0, 1].includes(j.returncode));
  if (S.broj !== null) { S.dossier = null; S.predaja = null; declReset(); loadCave(); }
}

function renderJobs() {
  const list = [...S.jobs.values()].sort((a, b) => b.id - a.id);
  $("#console-count").textContent = list.length ? `(${list.filter(j => j.running).length} radi / ${list.length})` : "";
  $("#job-tabs").replaceChildren(...list.map(j => h("button", {
    class: "job-tab" + (j.id === S.activeJob ? " active" : ""),
    onclick: () => { S.activeJob = j.id; renderJobs(); },
  }, h("span", { class: "st" + (j.running ? " spin" : "") }, j.running ? "" : (j.returncode === 0 || j.returncode === 1) ? "✓" : "✗"), `#${j.id} ${j.title}`)));
  const j = S.jobs.get(S.activeJob);
  const out = $("#job-output");
  const atBottom = out.scrollHeight - out.scrollTop - out.clientHeight < 40;
  out.textContent = j ? hrDash(j.text) : "Još ništa nije pokrenuto. Pokreni naredbu s bilo koje kartice.";
  if (atBottom) out.scrollTop = out.scrollHeight;
  // A running job spins in its tab and beside "Ispis" (seen with the console
  // folded too), and its output ends in a ticking "radi…" line: KORAK 3b's
  // cSurvey print says nothing for a minute (user, 2026-12-01).
  $("#console-toggle").classList.toggle("busy", list.some(x => x.running));
  if (j && j.running) {
    const s = Math.max(0, Math.round(Date.now() / 1000 - (j.started || Date.now() / 1000)));
    out.textContent += (out.textContent ? "\n" : "") + `⏳ radi… ${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  }
  $("#job-kill").disabled = !(j && j.running);
  $("#job-input").disabled = !(j && j.running);
  $("#job-copy").disabled = !j;
  $("#job-log").disabled = !(j && j.log);
}

function openConsole() {
  $("#console").classList.remove("collapsed");
  $("#console-arrow").textContent = "▾";
}

// one click from either height (user, 2026-10-22); the arrow still steps
// collapsed → open → tall → collapsed
function closeConsole() {
  const c = $("#console");
  c.classList.remove("tall"); c.classList.add("collapsed");
  $("#console-arrow").textContent = "▸";
}

// ── wiring ───────────────────────────────────────────────────────────
function parseCave(text) {
  const m = String(text).trim().match(/^(?:SB_?)?(\d{1,4})\b/i);
  if (m) return parseInt(m[1], 10);
  const needle = fold(text.trim());
  if (!needle) return null;
  const hit = S.caves.find(c => fold(c.name).includes(needle))
    || (S.sbIndex && S.sbIndex.rows || []).find(r => fold(r.name).includes(needle) || fold(r.syn).includes(needle));
  return hit ? hit.broj : undefined;
}

function wire() {
  document.addEventListener("click", e => { if (!e.target.closest("#help-pop")) closeHelp(); });
  document.addEventListener("keydown", e => { if (e.key === "Escape") closeHelp(); });
  $("#main").addEventListener("scroll", closeHelp);
  window.addEventListener("resize", closeHelp);
  const topHelp = (sel, key) => $(sel).append(helpBtn(key));
  topHelp(".sb-box", "top-sb");
  topHelp(".cave-box", "top-cave");
  $(".console-title").after(helpBtn("console"));
  const input = $("#cave-input");
  input.addEventListener("focus", () => { input.select(); openMenu(); });
  input.addEventListener("click", () => { if ($("#cave-menu").hidden) openMenu(); });
  input.addEventListener("input", () => { input.dataset.typed = "1"; S.menuIdx = 0; renderMenu(); });
  input.addEventListener("blur", () => setTimeout(() => {
    if (document.activeElement !== input) { closeMenu(); input.value = caveLabel(S.broj); }
  }, 120));
  input.addEventListener("keydown", e => {
    const items = S.menuItems || [];
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if ($("#cave-menu").hidden) openMenu();
      S.menuIdx = Math.max(0, Math.min(items.length - 1, S.menuIdx + (e.key === "ArrowDown" ? 1 : -1)));
      items.forEach((el, i) => el.classList.toggle("active", i === S.menuIdx));
      if (items[S.menuIdx]) items[S.menuIdx].scrollIntoView({ block: "nearest" });
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (items[S.menuIdx]) return pickCave(parseInt(items[S.menuIdx].dataset.broj, 10));
      const broj = parseCave(input.value);
      if (broj === undefined || broj === null) return toast("Nema takvog objekta.", true);
      pickCave(broj);
    } else if (e.key === "Escape") {
      closeMenu(); input.value = caveLabel(S.broj); input.blur();
    }
  });
  $("#cave-toggle").addEventListener("mousedown", e => {
    e.preventDefault();
    if ($("#cave-menu").hidden) { input.focus(); } else { closeMenu(); input.blur(); }
  });
  $("#btn-cave-clear").addEventListener("click", () => setCave(null));
  $("#btn-cave-folder").addEventListener("click", () => {
    if (S.cave && S.cave.leaves.length) openTarget({ what: "path", path: S.cave.leaves[0].path });
    else toast("Objekt nema mapu pod !Za digitalizirat.", true);
  });
  $("#btn-open-sb").addEventListener("click", () => openTarget({ what: "sb" }));
  $("#btn-quit").addEventListener("click", quitServer);
  $("#btn-refresh").addEventListener("click", () => loadAll(true).then(() => toast("Osvježeno.")).catch(e => toast(e.message, true)));

  $("#console-toggle").addEventListener("click", () => {
    const c = $("#console");
    if (c.classList.contains("collapsed")) openConsole();
    else if (!c.classList.contains("tall")) c.classList.add("tall");
    else closeConsole();
  });
  $("#console-close").addEventListener("click", closeConsole);
  $("#job-kill").addEventListener("click", async () => {
    try { await api(`job/${S.activeJob}/kill`, {}); } catch (e) { toast(e.message, true); }
  });
  $("#job-copy").addEventListener("click", () => {
    const j = S.jobs.get(S.activeJob);
    if (j) copy(j.display);
  });
  $("#job-log").addEventListener("click", () => {
    const j = S.jobs.get(S.activeJob);
    if (j && j.log) openTarget({ what: "path", path: j.log });
  });
  $("#job-input-form").addEventListener("submit", async e => {
    e.preventDefault();
    const field = $("#job-input");
    try {
      await api(`job/${S.activeJob}/input`, { line: field.value });
      field.value = "";
    } catch (err) { toast(err.message, true); }
  });
}

(async function main() {
  wire();
  S.tab = recall("cd.tab") || "home";
  S.noConfirm = recall("cd.noConfirm") === "1";
  const saved = recall("cd.broj");
  S.broj = saved ? parseInt(saved, 10) : null;
  render();
  try {
    await loadAll(false);
    if (S.broj !== null) $("#cave-input").value = caveLabel(S.broj);
    loadSbIndex();
    const jobs = await api("jobs");
    for (const j of jobs.jobs.reverse()) {
      S.jobs.set(j.id, await api(`job/${j.id}?since=0`));
      S.activeJob = j.id;
    }
    renderJobs();
    poll();
    heartbeat();
  } catch (e) {
    $("#main").replaceChildren(h("div", { class: "card note" }, "Ne mogu dohvatiti podatke sa servera: " + e.message));
  }
})();
