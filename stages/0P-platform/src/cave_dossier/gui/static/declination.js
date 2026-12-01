// 3N › Deklinacija — draw a cave's nacrt in geographic north (project 0008).
// Loaded after app.js (main page) or gost.js (guest page) and uses their helpers
// (h, icon, api, toast, helpBtn, render). The guest page sets window.DECL_TARGET
// to point the panel at its project folder; the main page keys it by Redni broj.
// The setting is deklinacija-objekt.json in the cave's folder (gui/declination.py);
// KORAK 2 applies it, and "Primijeni na _postp" turns a _postp that exists already.
"use strict";

const D = { key: null, data: null, loading: false, error: null, saving: false };

const declTarget = () => window.DECL_TARGET || {
  key: () => S.broj,
  label: () => `SB ${S.broj}`,
  get: () => api(`declination/${S.broj}`),
  save: body => api(`declination/${S.broj}`, body),
  run: which => {
    const a = S.catalog.actions.find(x => x.id === (which === "apply" ? "3n-dekl-apply" : "3n-dekl-off"));
    if (a) quickRun(a);
  },
};

const deg = v => (v === null || v === undefined) ? "–" : `${Number(v).toFixed(2).replace(".", ",")}°`;

function declReset() { D.key = null; D.data = null; D.error = null; }

async function loadDeclination(force) {
  const t = declTarget();
  const key = t.key();
  if (key === null || key === undefined) return;
  if (!force && D.key === key && (D.data || D.loading || D.error)) return;
  Object.assign(D, { key, data: null, error: null, loading: true });
  render();
  try {
    const data = await t.get();
    if (D.key === key) Object.assign(D, { data, loading: false });
  } catch (e) {
    if (D.key === key) Object.assign(D, { error: e.message, loading: false });
  }
  render();
}

// The page of the main dashboard (sidebar: 3N › Deklinacija).
function renderDeclination() {
  const out = [h("div", { class: "page-head" },
    h("span", { class: "stage-chip" }, icon("nacrt", "xl"), h("span", { class: "lbl" }, "3N")),
    h("div", {}, h("h1", {}, "Magnetska deklinacija", helpBtn("dekl3n")),
      h("div", { class: "sub" }, "Nacrt u geografskom sjeveru (Ng) umjesto magnetskog (Nm) – po objektu, isključeno dok ga ne uključiš.")))];
  if (S.broj === null) {
    out.push(h("div", { class: "card note" }, "Odaberi objekt gore desno – deklinacija se postavlja po objektu."));
    return out;
  }
  out.push(...declinationPanel());
  return out;
}

// The panel itself – the main page draws it as a page, the guest page inside KORAK 2.
function declinationPanel() {
  const t = declTarget();
  if (D.key !== t.key() || (!D.data && !D.loading && !D.error)) queueMicrotask(() => loadDeclination());
  if (D.loading || D.key !== t.key()) return [h("div", { class: "empty" }, "Učitavam deklinaciju…")];
  if (D.error) return [h("div", { class: "card note" }, D.error)];
  const d = D.data;

  const sessionDate = d.session_dates.length ? d.session_dates[d.session_dates.length - 1] : "";
  const tick = h("input", { type: "checkbox", checked: d.enabled });
  const date = h("input", { type: "date", value: d.date || sessionDate, style: "width:160px" });
  const manual = h("input", { type: "text", value: d.manual_value === null || d.manual_value === undefined ? "" : String(d.manual_value).replace(".", ","),
    placeholder: "npr. 4,35", style: "width:90px" });
  const errors = d.computed.filter(r => r.error);

  const save = async () => {
    // the date goes into the setting only when the operator changed it (D4:
    // prefilled from the survey's sessions, editable)
    const typed = date.value && !d.session_dates.includes(date.value) ? date.value : null;
    D.saving = true; render();
    try {
      D.data = await t.save({ enabled: tick.checked, date: typed, manual_value: manual.value.trim() || null });
      toast(tick.checked ? "Spremljeno – KORAK 2 će nacrt okrenuti u geografski sjever (Ng)."
        : "Spremljeno – nacrt ostaje u magnetskom sjeveru (Nm).");
    } catch (e) { toast(e.message, true); }
    D.saving = false; render();
  };

  const settingCard = h("section", { class: "card" },
    h("h2", {}, "Postavka objekta ", h("span", { class: "muted", style: "font-weight:normal" }, t.label())),
    h("label", { class: "opt-inline", style: "display:flex;gap:8px;align-items:center;font-weight:600" }, tick,
      "Ispravi magnetsku deklinaciju – nacrt u geografskom sjeveru (Ng)"),
    h("div", { class: "help", style: "margin:6px 0 10px" },
      "Isključeno: strelica sjevera piše „Nm ", sessionDate ? sessionDate.slice(0, 4) : "<godina>",
      "” i crtež ostaje kako je izmjeren. Uključeno: cSurvey okrene poligon i crtež za deklinaciju, strelica piše „Ng”. Sirovi podaci se ne mijenjaju."),
    h("div", { class: "row", style: "gap:18px;flex-wrap:wrap" },
      h("label", {}, "Datum istraživanja ", date,
        h("div", { class: "muted", style: "font-size:12px" },
          d.session_dates.length ? `iz datoteke: ${d.session_dates.join(", ")}` : "datoteka nema datum – upiši ga")),
      h("label", {}, "Ručna vrijednost (°) ", manual,
        h("div", { class: "muted", style: "font-size:12px" }, "prazno = izračun iz modela WMM"))),
    h("div", { style: "margin-top:10px" },
      h("div", {}, h("b", {}, "Koordinate: "), d.coords_text || "–"),
      ...d.computed.map(r => h("div", { class: r.error ? "bad-text" : "" },
        h("b", {}, `Sesija ${r.date || "bez datuma"}: `),
        r.error ? r.error : `${deg(r.value)} (${r.model})`)),
      errors.length && tick.checked ? h("div", { class: "card note", style: "margin-top:8px" },
        "S ovim datumom deklinacija se ne može primijeniti – KORAK 2 ostavlja nacrt u Nm. Ispravi datum ili upiši ručnu vrijednost.") : null),
    d.notes.length ? h("ul", { class: "warns" }, ...d.notes.map(n => h("li", {}, n))) : null,
    h("div", { class: "row", style: "margin-top:12px" },
      h("button", { class: "btn primary", disabled: D.saving, onclick: save }, D.saving ? "Spremam…" : "Spremi"),
      d.setting_path ? h("span", { class: "muted mono", style: "font-size:12px" }, d.setting_path) : null));

  const want = d.enabled ? "Ng" : "Nm";
  const postpStale = d.files.find(f => f.kind === "postp" && f.north && f.north !== want);
  const rows = d.files.map(f => h("tr", {},
    h("td", { class: "mono" }, f.name), h("td", {}, f.kind_hr),
    h("td", {}, h("b", { class: f.north && (f.kind === "postp" || f.kind === "resolved") && f.north !== want ? "bad-text" : "" }, f.label)),
    h("td", {}, f.sessions.filter(s => s.enabled).map(s => deg(s.declination)).join(", ") || "–"),
    h("td", { class: f.problem ? "bad-text" : "muted" }, f.problem || (f.gps ? "GPS uključen – ne diram" : ""))));
  const filesCard = h("section", { class: "card" },
    h("h2", {}, "Datoteke objekta"),
    d.files.length ? h("table", { class: "files" },
      h("thead", {}, h("tr", {}, ...["Datoteka", "Korak", "Sjever", "Deklinacija", ""].map(x => h("th", {}, x)))),
      h("tbody", {}, ...rows)) : h("div", { class: "muted" }, "U mapi još nema .csx/.csz datoteka."),
    postpStale ? h("div", { class: "row", style: "margin-top:12px" },
      h("button", { class: "btn primary", onclick: () => t.run(want === "Ng" ? "apply" : "off") },
        want === "Ng" ? "Primijeni na _postp (Ng)" : "Vrati _postp u magnetski sjever (Nm)"),
      h("span", { class: "muted" }, `${postpStale.name} je u ${postpStale.north}. cSurvey ga preračuna i okrene crtež; zatim ponovi KORAK 3a (3b i 3c slijede).`))
      : (d.stale_files.length ? h("div", { class: "card note", style: "margin-top:10px" },
        "Dovršeni nacrt (_postp_resolved) ne odgovara postavci – ponovi KORAK 3a, pa 3b i 3c.") : null));

  return [settingCard, filesCard];
}
