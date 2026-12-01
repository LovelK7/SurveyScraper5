# Session journal

One block per working session, **newest on top**: terse, concrete, honest about
limits. Appended by `/wrap-up` at the end of every session.

Entries before 2026-09-19 were written when the repo was organised as
`features/cave-dossier` + `features/csx-to-survey-pipeline` and used the
`2.1a`/`2.2b` part numbers. They are kept **verbatim**; read their paths and
numbers through the mapping in
[ARCHITECTURE.md](../ARCHITECTURE.md#the-labels).
`stages/3N-nacrt/sessions/SESSIONS.md` holds that stage's own frozen history.

---

### 2026-12-01 (continued) — 4G locality map: T5–T9, T11 a/c/d (agent) ✅

- **Did:**
  - **T5:** Leaflet 1.9.4 vendored in `gui/static/vendor/leaflet/`. Server `geo-map` (cached / build via
    `geo map --json`), `geo-hillshade` (token in the query) and `geo-lokalitet`.
  - **T6:** `static/geomap.js`: TK25 WMS plus *Bez podloge*, the hillshade overlay with an opacity
    slider, rings, the naselje outline, names by tier with distance and direction, chosen names with
    leader lines, the list ↔ map hover, click-to-toggle, D3 ordering, save and reset, and an offline
    fallback.
  - **T7:** `geo/locality_choice.py`.
  - **T8:** prefill source `operator` (no old-OSZ re-merge, a dopune correction row), the work-graph
    stale rule, and `geo locate` showing the choice.
  - **T11:** `geo/regional.py`: `otoci.gpkg` built by fetch-data, SB neighbours within 3 km, the
    nearest regional points within 30 km. D8 (the island) is in the finder.
  - **T9:** a 17-cave sweep, which led to new exclusion rules.
- **Result:**
  - Map checked in the real dashboard: SB 1220 (Risnjak, ticking reorders by distance) and SB 266
    (Krk, island outline, ★ Krk).
  - The sweep had no failures, a hillshade everywhere and 4.7–7.2 s per cave.
  - D8 and the new exclusion rules change no OSZ today. 28 island caves already name their island in
    SB, and only 1 of 1,475 SB caves has an empty Lokalitet.
  - 1128 tests green, doctor 0 fail.
  - Not run against a live leaf: *Spremi izbor* writes into the Drive, so saving was tested on the
    suite's fake Drive only.
- **Learned:**
  - RGI is full of generic TK25 labels ("Jama" ×831, "Spilja" ×306, "Škola" ×74, all typed `ostalo`).
    SB 399's automatic pick was a "Jama" 8 m from its own entrance.
  - The finder's keyword `naselje` missed "dio gradskog naselja".
  - DGU naselja polygons follow the coastline, so their union gives islands directly (Krk 406.7 km²).
  - A Leaflet map fitted while detached opens on the whole world.
  - `gdf or None` raises on a GeoDataFrame. The RGI client's offline cache had this latent bug.
  - `geo map` from cache costs ~6 s, mostly reading SB from the Drive (3.1 s), so the page shows the
    cached map at once and checks it in the background.
  - Bioportal's WFS has a protected-areas layer, and also a speleological cadastre
    (`katastar_speleoskih_rh`).
- **Next:**
  - The user's OK on the Bioportal protected-areas source, then T11(b).
  - The user looks at 3 caves in the dashboard.
  - `/publish`. `podaci/geo` now carries ~650 MB of DMV plus `otoci.gpkg`.
  - Backlog: an edge arrow for far regional names, a hand-typed name, label decluttering.

### 2026-12-01 — 4G locality map: plan, then T1–T4 (agent) ✅

- **Did:** The user asked for a map in the 4G tab. Plan written as
  [4G project 0001](../stages/4G-geo/projects/0001-locality-map/brief.md); the user settled D1–D9 (operator's
  choice > SB > auto, kept in `lokalitet-objekt.json`; small → regional; TK25 only; DMV for all SB caves;
  automatic regional name only when an island/park extent backs it; SB neighbours as suggestions).
  Then built T1–T4:
  - **T1:** `geo/mapdata.py` + `geo/scale_tiers.py` + `cavedossier geo map <broj>`. `NamedPlaceHit`
    keeps its x/y, `RGIClient.query_nearby` takes a radius, and `LocalityFinder.locate` takes pre-fetched
    hits, so the map asks RGI once at 5 km and the finder still decides on the 2 km subset.
    `unsuitable_reason` and `pick_auto_lokalitet` were factored out of the finder.
  - **T2:** `geo/hillshade.py`, a per-cave window ±4 km, seams mosaicked, 3857 at 8 m/px, black-with-alpha
    PNG via the stdlib.
  - **T3:** `fetch-data` fetches the DMV tiles under every SB cave (`--no-dem`); `gui/geo_status.py` +
    `GET geo-status`.
  - **T4:** app.js `TOP_GROUPS` became a registry; the 4G panel is *Jednokratno – Preuzmi geo podatke* with
    four chips.
- **Result:** On SB 1220 the map data matches SB's "Risnjak" to the regional RGI name and auto-picks Cajtige
  (752 m). The panel was checked in the real dashboard: folded with four green chips, and opening by itself
  with `✗ RGI toponimi` when the gpkg was moved aside. `fetch-data` fetched 13 new tiles (19 in all) in
  22 s. 1117 tests green, doctor 0 fail. The map page itself (T5–T7) is not built yet.
- **Learned:**
  - RGI has no extents. It has one WFS feature type of points, and Velebit, Ćićarija and Biokovo are one
    point each. That is why Lokalitet works by scale tier from `vrstaobiljezja`, matched as the whole value.
  - Named forests, as tier 2, flooded the list (32 of 44 names), so they are tier 1.
  - The DMV's 20 m grid has ~500 m block seams and TIN facets in the raw data. They are smoothed
    (σ ≈ 28 m) before shading. One 315° light read far better over TK25 than a multidirectional shade.
  - DGU stamps a faint "GEOPORTAL" watermark on TK25 WMS images.
  - The DMV for all SB caves is 19 tiles, about 650 MB, not the 6 guessed.
  - `provision._copy_from_crospeleo` crashed on `None` in prod (no sibling repo). Fixed.
  - A parallel session was committing 3N work, so this session's commits name their files.
- **Next:** T11 (regional names: islands from `naselja` land masses, the protected-area source checked
  with the user first) ∥ T5 (vendor Leaflet 1.9.4, server endpoints), then T6, the map UI. Check whether
  DGU's WMTS is free of the watermark.

### 2026-11-29 — 3N cross-sections: beside the cut, with cSurvey's own marker (agent) ✅

- **Did:** new KORAK 2 step `stages/3N-nacrt/production/tools/xsections.py`, run first in `fix_imported_linetypes.py` (postimport `xsections`, default on). Per `<crosssection>`: the sketch and its sign move together along TopoDroid's drawn cut line, past the sign's end, until clear of walls, shots, splays and already-placed sections (both ends tried, shorter push wins). In the plan the dashed `xsection … -id <name>` line becomes a native `cItemPlanCrossSectionMarker` (type 29, `planmarker` index, `markerposition`/`plandelta`/`left`/`right` from the drawn line and the walls). `wall_orient.borders_items(sections=False)` keeps section strokes out of the wall merge, orientation and cave area. `xsections.py` added to the kit list (`prod/build_csx_kit.py`) and to theme_round's cache inputs. 11 tests in `tests/test_xsections.py`; docs: tools README section, protocol step 4, 3N README, decision record.
- **Result:** on the user's GUI-saved `cer-1p (1)_backup.csx`, KORAK 2 places xx7 west and xx5 east of the passage. cSurvey loads the file, recalculates without moving anything, re-saves both markers as its own and prints them; KORAK 3a/3b run on the output. Not yet checked by eye in the cSurvey GUI, and unpublished.
- **Learned:** cSurvey imports the nested section sketch with `Location = (0,0)` (`cImportTopoDroidHelper.vb:366`), and only a warp carries it onto its sign. A GUI open runs `Calculate(False)` and never warps; the headless `recalc` (`Calculate(True)`) does. So a KORAK 1 pre-translation would be shifted twice, while a saved file is stable, which is why the fix belongs in KORAK 2. The marker's `markerposition` counts from the shot's `from` station, and `left` lies on the from→to bearing − 90 side even on a shot the calculation walks backwards (printed check, walls 0.85 / 3.04 m). Headless import of a raw TopoDroid file fails whenever w3.org rate-limits (429) the SVG DTD that cSurvey's sign gallery fetches.
- **Next:** the user runs KORAK 2 on a real cave with sections and checks the result in cSurvey, then `/publish`. Backlogged: profile marker, the 4 m reference cross, station sections, the DTD 429.

### 2026-11-25…26 — Gost: 3N for a survey that is not in SB (agent) ✅

- **Did:** The user asked for a demo route: a caver from another club brings a survey, the data is typed by hand with no SB link, and 3N runs as normal.
  - 4S `sastavnica/gost.py`: guest projects (local folders under `%LOCALAPPDATA%\CaveDossier\gost`, `CAVEDOSSIER_GOST_DIR` overrides), `podaci.json`, and `run_gost_nacrt`. It uses the same template, renderer and composer as `nacrt`, with precedence typed > measured > geo from the typed HTRS > stub. A typed katastarski broj is allowed. The Estavela logo is redacted (vector art inside `LOGO_BOX` only, border kept) and a `logo.png/.jpg` in the folder replaces it.
  - CLI: `cavedossier gost new | list | nacrt`, and `gui --gost`.
  - 0P: a separate **/gost** page on the same server (`gui/gost.py`, `static/gost.html|js`): new project, drag-drop upload (never overwrites), the cells form with the measured values as placeholders, and the steps (catalog 3N actions by file path, every file checked against the project, plus `gost nacrt`).
  - Round 2 (user): per-symbol mapping, the theme and a visual Raspored. `mapping.js` is reused unchanged except for one hook (`window.MAP_TARGET`). `gui/mapping.py` gained `view_folder/save_folder/reset_folder`, which the by-broj functions now call. The 3a sheet picker was ported. `/gost#mapiranje` opens the mapping view directly.
  - Round 3 (user): Špilja Mot DEMO failed 3c on every layout (exit 99, profile 27.5 mm vs 25.1 mm reserved). 4S `compose.ink_bbox` now uses `_visible_extent`, which cuts each path to its clip stack; `cut_edges` keeps the raw extent.
  - Also committed: the user's own pending 6P change (a Zagađenost narrative that says "Nije zagađen" agrees with NE), the matching app.js OSZ line, and the promo deck.
- **Result:**
  - Validated through the API on SB 1220's files: KORAK 1 on a raw `.csx`, then 3a, 3b (real cSurvey) and 3c on its postprocessed file, giving a 1:200 sheet with 18/16/-5 m.
  - The page was screenshotted in headless Edge: the 3a sheets, the theme picker and the full Mapiranje on a guest project.
  - Špilja Mot now composes at 1:400/1:300.
  - 1073 passed, 1 skipped; the doctor shows 0 fail.
  - Not run: KORAK 2 with a custom mapping on a guest survey, because it needs the manual cSurvey save first.
- **Learned:**
  - cSurvey hatches an area with long parallel lines clipped to its outline. `get_drawings()` reports the unclipped boxes, about 6 mm past the visible ink on a flat profile. `get_drawings(extended=True)` carries the clip stack (a clip at level n holds the deeper levels); `get_bboxlog()` does NOT clip.
  - KORAK 1–3b already took a file path and never read SB, and `tdx_mapping.find_override` finds the override beside the survey file, so the guest route needed no 3N script change at all.
  - Classic scripts share one global lexical scope, so loading `mapping.js` beside `gost.js` required no duplicate top-level names (the guest page's own `themePicker` had to go).
- **Next:** `/publish`, so the page reaches prod. A guest on their own laptop still needs a launcher that does not assume the Estavela Drive (backlog). Re-run 3c on any archive cave that was refused for an oversized profile or plan.

### 2026-10-22…23 — The dashboard on the Drive: prod v2.0, one launcher, every .bat retired (agent) ◐

- **Did:** The user asked how the dashboard should run for others: "a priming script, then open an HTML file?" The answer: no. The page needs its server, because of the token and the runs. So **one launcher primes and serves**.
  - User decisions: retire every `.bat`; hidden server that stops itself; 6P visible to everyone.
  - 0P `gui/server.py`: `--state-file` writes `{url, port, pid, token, root, started}` and removes only its own file on exit. `--idle-minutes` runs a watchdog that stops after N idle minutes, but never during a job.
  - New API calls: `POST /api/ping` (every authorized call counts as activity) and `POST /api/shutdown` (409 while a job runs, unless `force`).
  - The page pings every minute, has a **Zatvori** button, and shows a red banner once the server has stopped.
  - Catalog: `3n-k9` (zip rescue, new `zip` file kind), `3n-k0-settings`, `3n-k0-local`.
  - `tools_dir()` finds `<workspace>/csx-alati`. 3N `csurvey_driver.drive_csurvey_dir()` falls back to `LOCAL_DRIVE_ROOT/!!!Digitalizacija/Software/csurvey64`.
  - `prod/build_prod.py`: one `SurveyScraper5.bat` (no version in the name); the bundle carries the kit's `TOOLS`, `inspect_survey.py` and the themes as `csx-alati/`; `_archive_old` sweeps every `cavedossier_*`/`csurvey_*` file and `csurvey_alati/`.
  - `bootstrap.ps1`: the install as before plus `[sb-write]`, then KORAK 0 once per install (after the `.env`). Then the dashboard: reuse it, stop an older version, or start it hidden (`Start-Process -WindowStyle Hidden`, logs `gui_*.log`) and open the browser.
  - `build_csx_kit.py --publish` refuses; `theme_files()` is shared with the prod builder.
  - The Croatian guide was rewritten. Docs updated: prod/README, drive-layout, 0P README, commands, ARCHITECTURE, decision record, the `/publish` skill (now single-kit) and the 3N docs.
  - **Published prod v2.0** (commit f2824a7). It also carried the work since v1.10, including another session's uncommitted 6P Z/Zagađenost/Ledenica fills (complete, documented and tested).
- **Result:** 1044 tests green, 11 of them new. Doctor 0 fail.
  - Live on the dev venv: a hidden server outlived its closed console, a second run reused it, a 1-minute idle setting stopped it 70 s after the last ping and cleaned up, and a "newer version" run stopped the old one.
  - On the Drive: only `SurveyScraper5.bat`, `PROCITAJ_ME.txt`, `VERZIJE.txt`, `v2.0/`, `podaci/`, `_arhiva/` remain. 14 items were archived. The bundled 3N tools start from the published zip.
  - **Not run anywhere yet:** a full first-run install (pip, Chromium, geodata, KORAK 0) on an operator machine.
- **Learned:**
  - `cavedossier.exe` and the venv's `python.exe` both hand over to a child process, so the launcher can't recognise its server by pid. It uses the `started` time in the state file instead.
  - The 3N tools found the shared cSurvey by their own position on the Drive (`csurvey_alati/../../Software`). Moved into `%LOCALAPPDATA%`, they need `LOCAL_DRIVE_ROOT`, which is why KORAK 0 must run after the `.env` is written.
  - "6P for everyone" silently needed the `[sb-write]` extra, which the old prod install never had.
  - `git check-ignore data sb-sync` prints nothing by design: only their contents are ignored, so their READMEs and `data/people/` stay tracked. The `/publish` guard is satisfied in substance.
- **Next:** tell the operators. Watch one operator machine's first double-click end to end. Rewrite `tdx-processing-protocol.md` around the dashboard's 3N page once operators have switched.

### 2026-10-22 — 6P predaja: the archivist's last gate and one-click delivery; the SUE gate leaves 5D (agent) ◐

- **Did:** Built M6's delivery as `cavedossier deliver <Redni broj>` (new subpackage `cave_dossier.predaja` in
  `stages/6P-predaja/src/`).
  - `plan.py` — the read-only last gate + plan + review material.
  - `stamp.py` — the katastarski broj over the Nacrt's `0000`: a redaction tight to the span's middle, the
    number set at the same centre/baseline/size, the Illustrator `/PieceInfo` stripped. Also into the OSZ's v10
    cell.
  - `apply.py` — stage the stamped docs → SB → copies into the archive dirs → stamped copies into the leaf →
    leaf to `Arhiva/<broj>_<Ime>/` → manifest after every step, resume under a reserved number.
  - `gate.py` — the SUE rules.
  - 2B `safe_io.write_row_via_excel_com`: one Excel session, the row re-found by Redni broj, a guard callback,
    formula cells refused, closed unsaved on refusal.
  - Dashboard: the **6P page**, which replaces the mockup:
    - the verdict and the proposed number;
    - the Nacrt rendered inline (`media.thumbnail` now renders PDFs; `THUMB_SIZES` gained 800);
    - OSZ, photos, karta, people, SB row and leaf, all openable;
    - every file move and SB cell before→after;
    - a tick box and an always-asked confirm that runs the `deliver-apply` catalog action pinned to the reviewed
      number.

  Workflow step "predaja" opens 6P. Config `archive.arhiva_dir`.

  **Then, on the user's correction ("izjava is not a gate for SUE, for CroSpeleo it is"):**
  - 5D refactored to **one gate, CroSpeleo**: `GateLevel`, `applies_at` and the per-rule `level` removed;
    `ReadinessReport.ready`; `to_view` has `gate`; `report --gate` removed; `people check --broj` reports
    CroSpeleo.
  - 6P's `gate.py` holds the old gate-1 SB rules without izjave.
  - Workflow lists izjave + CroSpeleo after Predaja.

  Docs: 6P README + `m6-delivery-design.md` rewritten (the user asked for the latter), the 5D README rewritten,
  two design-decisions entries, ARCHITECTURE / STATUS / commands / drive-layout / glossary / 5O / 0P / CLAUDE.md.
- **Result:** 1031 tests green (25 in 6P), doctor 0 fail.
  - Validated: a live dry run of the intake; the stamp on SB 968's real Nacrt + OSZ (visual + Word COM: Arial
    18 bold, 81 controls intact).
  - SB rehearsal on a **copy** of the sandbox with real Excel: cells written; `Link …` / `Godina …` formulas,
    3 data validations and all 18 VBA modules intact; a second run refused by the guard.
  - A full `--apply` on a scratch Drive tree with real Excel.
  - SB 968 went from blocked (F.Karabaić's izjava) to **ready, 902**.
  - **Not run live** — no live SB write, no live Drive move.
  - The first rehearsal run hung once after Excel's save (not reproduced).
  - Not built: the `/` filler, `--rollback`.
  - The running dashboard could not be reinstalled over (exe locked) — the editable install still works;
    `olefile` added to the venv for the VBA check.
  - This commit also carries other uncommitted 2026-10-21/22 work found in the tree: 4F author-rename of
    processed photos, a 4O prefill tweak, the nav dots in `app.js`.
- **Learned:**
  - In the live SB, `Link Nacrt`, `Link Zapisnik` (`HYPERLINK(".\!!Nacrti\"&B…)`) and `Godina zadnjeg
    istraživanja` (`RIGHT(O…,4)`) are **formulas** — delivery must never write them (the 2026-09-02 design
    planned to).
  - Numbered rows say `ok` in Napomena (768/901), so the queue flag becomes `ok[, note]`.
  - The SUE column is dense 1…901 (16 caves numbered by hand since September).
  - The archive writes the number bare/3-digit (`886` in 886.pdf's title block and 886.docx's cell).
  - Excel's save shrinks `vbaProject.bin` (the `__SRP_*` compiled cache) and drops empty styled cells in the PQ
    view sheets — benign.
  - Bash heredocs with long Python bodies containing `'''` broke the Bash tool — write scripts to the scratchpad
    instead.
- **Next:** the user restarts the dashboard and the archivist does the first live delivery (SB 968 → 902;
  maybe re-run 3N KORAK 3c first — its Nacrt predates the OSZ). Then: the `/` filler, a stored sign-off, prod
  launcher.

### 2026-10-10…12 — 3N symbol themes on the ss5 reference survey; clipping rules in KORAK 2 (agent) ✅

- **Did:**
  - Ran the user's purpose-drawn survey (`example/ss5_mapiranje/krkuž_uskrs-2p[_v2].csx`, 136 items) through the
    real chain – KORAK 1, headless import, KORAK 2, both themes, plan + profile prints – as
    `runs/2026-10-10-ss5-baseline` and round `r13-ss5`; runner kept as `projects/0007-symbol-themes/ss5_round.py`.
  - r13 from the user's 17 comments: new area field `outline` (`themes._outline`, `theme_apply._theme_area_outline`,
    a library pen so undo/switch stay byte-identical) – no outline on any area except water (blue); wall:ice width
    3.5; wall:underlying dash [14, 2.5]; stock spring/sink glyphs normalised into `themes/boja/signs/`, `rotate -90`,
    `outline_pen`, blue; water-drip/air-draught size 1.5; centerline `PlotPenStyle` Dash → Dot. Re-split the
    11:16 drawing (new wall:blocks/debris units, blocks sign).
  - KORAK 2 (`fix_imported_linetypes.py`), three new `postimport` rules with defaults: `borders_unclipped`
    (Borders-layer lines get `clippingtype="1"`), `unclipped_lines: ["abyss-entrance"]` (by recovered TopoDroid
    name, `unclip_named_lines`), `label_wrap: 25` (`wrap_label`, line breaks at spaces). 5 new tests.
  - Docs: `findings/walls-and-clipping.md`; brief restructured with a §0 "Where it stands" and §3.9 history (user:
    the brief had become hard to read); themes README + cheatsheet rows.
- **Result:** both themes print on ss5 with every item's name recovered; the user's missing wall:blocks/debris and
  entrance border are back with clipping off; long label prints on three centred lines (print-checked). 366 3N tests,
  defaults check and pipeline doctor clean. Not published (kit v1.8). r13 itself not yet judged by the user.
- **Learned:**
  - cSurvey's cave area is only the type-4 cave-border items (`cDesign.GetCaveClippingRegions`); with the default
    clipping every item below the Borders layer **and** every Borders-layer line is cut to it (`cClipping.vb:300`).
    So KORAK 1's `wall:blocks/debris/ice → border` lines, borders outside the cave and the wider `abyss-entrance`
    ring (→ overhang, floor layer) were cut. Clipping can't simply go: it trims slope/overhang overshoots at walls
    (`ClipBorder` = 2 print vs normal, `ss5_plan_odrezano.png`).
  - cSurvey's stock spring/sink glyphs point right; TopoDroid's point up – hence the user's "turn 90° CCW". The
    importer keeps spring's orientation (first guess, a dropped angle, was wrong and reverted).
  - A label never wraps in cSurvey, but a newline in `text=` prints as a centred line break (`GraphicsPath.AddString`).
  - The user's own `_prep` files were direct imports of the raw export (no KORAK 1) – the operator rule "import the
    `_prep` KORAK 1 writes" is easy to miss when the user names a save `_prep` too.
- **Next:** the user's answers on r13 (stalagmite outline? lighter blocks/debris tiles?), the next round; then the
  all-walls + pit-ring cave area (findings §4), `theme_round.py` on ss5, sign-off, `/publish` kit v1.8.

### 2026-10-07…08 — 3N symbol themes: rounds r9–r12, Tema on the dashboard, theme step in KORAK 2, labels → glyphs (agent) ◐

- **Did:**
  - Tuning rounds r9–r12 via `/theme-round`: abyss-entrance denser, ceiling-step 1100, snow = ice, stalagmite =
    user, wall:presumed width 3.5 + dash [14, 5] (PDF vectors: 0.127 mm = wall), new wall:blocks / wall:debris /
    wall:ice / user line + area entries (butted, no base line on blocks/debris, ice line in ice blue), user area
    upright. Blocks: `crop: none` dropped.
  - `theme_svg.close_subpaths`: the split closes filled open polylines.
  - **T4:** `gui/mapping.py` `theme_list` / `theme_view` (sign tinted, line strip on the print's side via
    `theme_apply.side_for`, area sample), `GET /api/mapping-theme/<id>`, a **Tema** card in `mapping.js`. The theme
    is `"theme"` in `tdx-mapping-objekt.json`; `tdx_mapping.diff/merge` carry it.
  - **T5:** `theme_apply.korak2_step` + `find_pre`, called last by `fix_imported_linetypes.py` (fail-soft,
    `--no-theme`). `build_csx_kit.py` v1.7 ships the four theme tools and `csurvey_alati/teme/`. Launcher text and
    operator guide updated.
  - **T9:** a KORAK 1 label whose TopoDroid name has a theme glyph becomes a sign item (type 6, no `sign=`); `anchor`
    stays `f`; undo restores it. Undo now runs before name recovery.
  - `mud` → `sand` in the shared mapping (`/csurvey-defaults`, d5b76fe).
  - T6 prints of SB 1103 (`runs/2026-10-07-t6-sb1103`).
- **Result:** 496 tests green (3N + 0P + prod), doctor 0 fail.
  - Live checks: bunker_studena KORAK 2 → boja (22 signs, 9 lines, 2 areas) printed headless, also run from the
    staged kit. Mockup through KORAK 1 prints labels / club glyphs / club glyphs. boja → crno-bijelo → boja is
    byte-identical. Dashboard checked in Chromium.
  - Not done: kit v1.7 not published, and the user did not sign off. They want a purpose-drawn test survey first.
- **Learned:**
  - `crop: none` merges a tile into one even-odd path, so a shape inside another cancels to a ring.
  - cSurvey fills an open SVG subpath only if closed.
  - Every tile shape is edged with the brush pen, read only from each view's `<options>` designproperties. It
    prints at one device pixel (0.375 pt) and can't be thinner (r12 tried 0.02, reverted).
  - In a tile cSurvey paints all white shapes first, then the coloured ones. So white-inside stones = white shape
    + outlined-stroke compound ring (probe verified; cheatsheet "White-filled pieces").
  - The mockup's `wall` is a medium (pen 2) line; the heavy pen 1 draws the frames.
- **Next:** the user draws a reference survey with as many symbols as possible. Then: run it through KORAK 1 →
  import → KORAK 2 + theme, sign-off, `/publish` csx kit v1.7, close 0007. Open: B/W shot line stays orange-brown;
  debris heavy in B/W.

### 2026-10-04…07 — 3N symbol themes: custom SVG signs, lines and areas, colour and B/W (agent) ◐

- **Did:** Researched viability (cSurvey clipart/pen/brush code + the 3N pipeline) and opened
  [project 0007](../stages/3N-nacrt/projects/0007-symbol-themes/brief.md). Then orchestrated
  background agents through these tasks:
  - **T1** `theme_svg.py split|normalize|check`: Illustrator export → cSurvey-safe SVGs (arcs → cubics,
    transforms baked, invisible shapes dropped, strokes outlined for units/tiles, real SignEnum numbers);
  - **T8** `tdx_name_recover.py`: TopoDroid names back after import, 100 % on every pair incl. a real cave;
  - **T2** `themes.py` + `production/themes/{boja,crno-bijelo}`: schema with extends/monochrome/render/
    pattern/rotate, validated by `check_defaults.py`;
  - **T3** `theme_apply.py`: signs (glyph pool + colour, pen off), lines (library pens, decorations,
    dashes, style-None meander/T units), areas (scatter tiles, solid, pattern), byte-exact undo/switch;
  - `make_theme_mockup.py`: a mockup survey with every symbol, imported headlessly.

  The user drew the art in Illustrator (`drawing_catalogue.svg`, reviewed over three passes), and we tuned
  it together over print rounds r1–r7 (`projects/0007-symbol-themes/runs/`). The compass splice in
  `nacrt_finish.py` was factored into shared helpers, fixing its hash.
- **Result:** Both themes print correctly from the installed cSurvey on the mockup. Confirmed on the
  prints: rope red, ice teal, blue/black 45° water, ceiling-step `⊤ ⊤ ⊤`, slope triangles on the line,
  sparser tiles. 347 3N tests green; the doctor shows 0 fail. Limits:
  - not in the kit and no dashboard selector yet;
  - meander rails break on curves (accepted);
  - `blocks` scatter is uneven on some seeds;
  - labels (danger/plus/minus) are still labels in real caves (T9).
- **Learned:**
  - cSurvey keeps only SVG geometry: any non-white fill takes the item colour and strokes take the item
    pen. Decorations and tiles paint fills only.
  - Clipart ids are SHA-1 written as unpadded uppercase hex.
  - Decoration spacing is in rasterised points, not metres, and 0 is read as 100.
  - Style None (98) switches the base stroke off natively.
  - The importer keeps coordinates (only the order may reverse), so names are recoverable.
  - The importer adds +90° to `air-draught`/`water-flow`.
  - `csurvey:rotationangledelta` is never read.
  - cSurvey's *Replace with…* crashes (NullReference) in 2.15.2858.
  - Imports can fail with HTTP 429 because gallery SVGs reference the w3.org DTD.
  - A style-None pen plus item transparency would crash rendering.
- **Next:** T4 (Tema dropdown on Mapiranje simbola), T5 (kit + theme step in KORAK 2 → `/publish`),
  T9 (labels → glyphs), then T7 (tune in cSurvey + harvest) if wanted.

### 2026-10-04 — 4O `osz provjera`: the obligatory OSZ fields, before 3N (agent) ✅

- **Did:** new `osz/provjera.py` + `cavedossier osz provjera <broj> [--json]`. It reads the leaf's
  zapisnik (same pick as KORAK 4) and lists the empty obligatory fields in two groups. *Prije 3N* is
  Nacrt uredio, Crtali, Mjerili, Članovi ekipe and Datum. *Obvezno za katastar* is the OSZ-sourced 5D
  gate rules, the checkbox groups included. The survey cells KORAK 4 writes are listed apart as
  "3N upisuje". Dashboard: `Step.warnings` in `gui/workflow.py`, read with the same single OSZ read.
  The list sits under *OSZ popunjen (Word)*, and a 3N gap keeps that step `todo`/SADA. KORAK 3c warns
  "Sastavnica će ispisati ? za: …" (or that the composed nacrt has `?`). The 4O tab got the
  *Provjeri obvezna polja OSZ-a* card. 7 + 1 tests. Docs: 4O/0P READMEs, commands.md, a decision
  record entry, STATUS, ARCHITECTURE (B7 row). Also committed: the "Ne pitaj više" dashboard
  confirm switch that was already uncommitted in the tree at session start.
- **Result:** 829 tests green, doctor 0 fail. The live sweep read all 46 v10 zapisnici. Nacrt uredio
  is empty in 41 of them, so the warning will show on most caves. Legacy 1443/1453 get the "migrate
  with `osz prefill`" message.
- **Learned:** the v10 checkbox groups can be told apart by label alone, since every label is unique
  across groups, so "any tick in the group" needs no cell addresses. Placeholder text (`?`, `/`) has
  to count as empty, because 4S's `_people` drops it and prints `?` anyway.
- **Next:** a prod launcher for `osz provjera` at the next `/publish`, and derive the list from
  `dossier/gating.py` once 5D reads the OSZ cells (both in the backlog).

### 2026-10-04 — 3N KORAK 4: the measurements into the OSZ from the Nacrt's side; 4S under 3N (agent) ✅

- **Did:** the user picked option A for the second prefill pass: a 3N step rather than a walk back to
  4O. New `osz/izmjera.py` + `cavedossier osz izmjera <broj>` — opens the OSZ already in the leaf and
  writes only the measured cells (lengths, depth, Broj/Širina/Visina ulaza) with the prefill's
  precedence, `_stari_<datum>` backup, Word-lock refusal, no-op when nothing changes, the entrance
  reading by the zapisnik's own Vrsta objekta ticks. Prod launcher `osz_izmjera`, kit launcher
  `csurvey_4_upisi_osz.bat` (calls the launcher beside it, like KORAK 3c does). Dashboard: the
  spajanje step is now 3N's `3n-k4` after 3c; KORAK 4's sidecar carries the OSZ's mtime before/after
  so its write does not make 3c stale while a hand edit still does. Nav: sub-pages (Mapiranje,
  Sastavnica) drawn alike under 3N — indented, the parent's chip; 4S got `Stage.parent`.
- **Result:** 794 tests green (6 new for izmjera, gui at 76); doctor clean; the kit renders the new
  launcher; `osz izmjera 1220` live reports every cell as already written and touches nothing.
- **Learned:** editing a filled v10 document in place works with the same `OszDocument` + address
  fill calls the prefill uses on the template — only the save must never target the file being
  read. A step that rewrites a file other steps depend on needs to leave a trace of *what* it
  changed, or every staleness rule built on mtimes turns into a loop; the sidecar's two mtimes are
  that trace. The CLI module has no EXIT_OK — success is a bare 0.
- **Renamed the same day (user):** the new step is `cavedossier osz backfill <broj>` (module `osz/backfill.py`,
  prod command `osz_backfill`, kit launcher looks for `cavedossier_osz_backfill_v*.bat`); the former `osz backfill`
  (filled OSZ → SB review CSV) is `osz dopune` (module `osz/dopune.py`, dashboard action `osz-dopune`), named after
  its output `dopune-sb-iz-osz.csv`. Docs, decision record (rename note under the 2026-08-30 section), CLAUDE.md,
  README, module map and pipeline.yaml follow; journal history untouched.
- **Next:** `/publish` prod bundle + csx kit together (KORAK 3 needs `entrance_dims.py`, KORAK 4
  the `cavedossier_osz_izmjera` launcher); re-run KORAK 3a/3b + 4 for SB 1103 and 1256.

### 2026-10-03 (evening) — 3N/4O: entrance dimensions shipped end to end (agent) ✅

- **Did:** phase 3 of project 0005 through `/feature-dev`. New `production/tools/entrance_dims.py`
  (the prototype ported: splays first with the best-aligned splay per direction, Borders walls split on
  the `B` flag with short fill joins as fallback at the narrowest cave-side point, both the horizontal
  and the pit reading, Broj ulaza from the plan's entrance signs, rule 5). `nacrt_finish.py` calls it
  after the entrance decision, settles two disagreeing signs toward the highest station (Tavnjak) and
  reads station `d` from `<tcon><p>`; `csurvey_driver.py` copies `entrance_size` into
  `_dimenzije.json`; the csx kit list ships the module. 4O `osz prefill` fills Broj / Širina /
  Visina-duljina ulaza (one decimal, comma), choosing pit vs horizontal by the zapisnik's ticked
  *Vrsta objekta* once the old OSZ is read, and `_same_measurement` compares such cells at a tenth.
  Tests: `test_entrance_dims.py` (14), tie-break tests, 4O entrance tests — 784 green. Docs: stage
  READMEs, commands, decision record, ARCHITECTURE B6, STATUS, brief closed, board, backlog.
- **Result:** live on SB 1220: KORAK 3a + 3b re-run on the Drive file, `osz prefill 1220 --offline`
  delivered the OSZ with Broj ulaza 1, Širina 0,6, Visina/duljina 1,4 and Duljina 18 / 16 / Dubina 5 /
  Visinska razlika 10; the old document survives as `_stari_2026-10-03`. The prod csx kit on the Drive
  does not carry `entrance_dims.py` until the next `/publish` — the KORAK 3 launcher there would
  ImportError.
- **Learned:** the OSZ prefill reads the dimensions BEFORE the old OSZ, so a choice that depends on
  the zapisnik's ticks has to be redone inside the migration step. The finisher's own warnings must
  stay quiet about how a reading was obtained: the pit reading of a horizontal entrance is always a
  little lame and would warn on every cave — such notes live in the block only. `_same_measurement`
  did `int(measured)` and would have crashed on the first `0,6`.
- **Next:** `/publish` the csx kit (v1.4) so operators' KORAK 3 gets the module; re-run 3a + 3b for
  SB 1103 and 1256; optionally Sopača's station 5.

### 2026-10-03 — 3N: walls — which side is the cave; KORAK 2 merges, turns and orders them (agent) ✅

- **Did:** project 0006 from problem to prod. Read how cSurvey imports, merges, reverses and fills wall
  sequences (`../cSurvey`). Prototypes in `projects/0006-wall-orientation/findings/` (interior vote,
  orient/reorder, fill renderer, two Merge emulations). Promoted to `production/tools/wall_orient.py`
  (stdlib), called by `fix_imported_linetypes.py` (KORAK 2) behind `postimport.wall_merge` /
  `wall_orientation` / `wall_reorder` (json + dashboard Mapiranje switches); 14 tests
  (`tests/test_wall_orient.py`); guide, protocol, settings, decision record (two sections), STATUS,
  kit file list. Published: csx kit v1.6 + prod v1.9 (`4fb2319`).
- **Result:** Golobreška: the tool reverses exactly the hook the user reversed by hand (equal but for one
  coordinate cSurvey re-rounded). Hrčava's corrupt profile 35.1 → 7.1 m of fill joins; the user's own
  repair untouched. Rebuilding the user's hand merges from scattered strokes: 100 % (cSurvey's Merge
  16-50 %), except 272's plan. Fresh imports (sp7, Sopača, Tavnjak, krk_27, bunker) come out as one
  outline each; sp7's two surface lines stay out. cSurvey opens and re-saves every output with identical
  points and pens; a second run is a no-op. Limit: the PDF print does not show the fill, so the visual
  fill check is the user's first real cave.
- **Learned:** the culprit is the merge, not the import — every cSurvey Merge runs `ReorderSequences`
  (`cPoints.vb:1084-1145`), a greedy nearest-end walk that reverses strokes (a coin flip at an entrance
  mouth); orienting strokes before a merge does not survive it. A global "cave on the right" rule is
  wrong (TopoDroid strokes have no convention in practice; consistently-other-way items broke) - only
  agreement inside one border matters. Profile splays are interior only up to the first wall they cross;
  the entrance fan into the sky is not interior. Only cave-border areas may block sight (ledge lines
  across a shaft hid a whole wall). A bare `S` point flag inherits the previous point's segment binding;
  `<pointsjoins>` reference `layer,item,point` indices. Surveyors draw terrain with the wall pen - "no
  survey in sight" is what keeps it out.
- **Next:** the user runs KORAK 2 on the next real cave and checks the `_lt` fill (closes 0006).

### 2026-10-03 — 3N: entrance dimensions — corpus of 11 surveys (agent) ✅

- **Did:** ran project 0005's prototype over `stages/3N-nacrt/example/csx_entrances/` (11 surveys: 2 raw
  TopoDroid exports, `_pp`, `_lt`, `_lt_fin`). Added raw-export support (stations traversed from the shots,
  `direction="1"` = extend left; `wall` lines as walls), a pit test by diving splays, one source per opening,
  a sign tie-break toward the highest station, and `findings/run_corpus.py`. Reports + plots in
  `findings/corpus/`; table in the brief.
- **Result:** 9 of 11 plausible (272 1.6 × 3.3, bezdanka 4.7 × 8.4, cepavpic 1.1 × 2.4, krk_27 3.5 × 4.8,
  krk_37 0.9 × 1.4, sp7 2.7 × 2.2, Bunker 2.6 × 1.5, Tavnjak 2.0 × 6.2, Golobreška 1.1 × 1.7); two flagged
  (Sopača 13.6 × 17.5 from a station outside the drawn plan; pljeskavica 0.9 × — with no profile at the
  entrance). Awaiting the user's per-cave verdict.
- **Learned:** for pits the splay cloud is consistently smaller than the wall footprint, because the walls
  around a rim station draw the chamber below the mouth — the user's instinct to prefer splays for pits
  holds on every pit. A splay-based pit test is needed: bezdanka's first shot is flatter than 60° yet six
  of sixteen splays dive. Mixing a splay on one side with a wall on the other gave pljeskavica 0.6 where
  the walls say 0.9 — one source per opening. Tavnjak: the plan's entrance sign sat on a ledge 20 m down
  the shaft while the profile's sign and the highest station agreed on the rim; `decide_entrance` takes
  the plan on disagreement, so that rule needs the user's call. The sp7 crash was my own call passing
  station names where `decide_entrance` wants `Station` objects, not a finisher bug.
- **Settled the same day (user):** Tavnjak's entrance is 8 (the plan sign was on the wrong station) - the
  sign tie-break toward the highest station is accepted; pljeskavica is a pit - its type cannot be read from the
  geometry (35° first shot, flat rim splays), so the cave's type comes from the registry (SB / OSZ) with geometry
  as fallback. Pljeskavica → 4.7 × 8.5 from its splays.
- **krk_27 (user):** the entrance is station 0, not 3. The data genuinely puts 3 on top (2→3 at +86.6°, up-splays
  at 2, profile walls 26 m up) - it is a blind aven whose dome is drawn 0.2 m above 3. New guard: a highest-station-only
  choice with a drawn roof within 1 m above it falls back to the survey's first station, with a warning to draw the
  entrance sign; `--entrance` / `entrances.json` for when the operator knows. The numbers at 0 are the chamber, not the
  opening - nothing in the survey describes krk_27's entrance.
- **Rule 5 (user, evening):** the entrance sign is a requirement for the size - no sign, no surface leg, no
  operator's word = a warning ("nacrtaj znak ulaza") and no number; the highest-station guess never yields a
  size. Plus a roof test for pits (a wall drawn > 0.3 m straight above the station = not on the rim). Corpus:
  7 measured, 4 declined (cepavpic, krk_27, krk_37 without a sign; Sopača under a roof - its 13.6 × 17.5
  withdrawn). Nothing left to vouch.
- **Correction (night):** the user had swapped krk_27 and krk_37 - krk_27's entrance is station 3, the top of the
  shaft, exactly as the data said. The blind-dome guard and the pit roof gate built on the mix-up are removed; rule 5
  stands. Corpus: 8 measured, 3 declined without a sign; Sopača measures again (13.6 × 17.5) and stays flagged.
- **Next:** phase 3.

### 2026-10-03 (later) — 3N Mapiranje review round, en dash everywhere, speleo 2 set (agent) ✅

- **Did:** On the user's review of the new page: the Mapiranje nav row now appears only while 3N is open
  (indented sub-row); the KORAK 1 symbols section moved above the KORAK 2 sections; the sizes table stopped
  inheriting the dashboard's `.kv` grid (it overflowed); the status card always keeps its "Nespremljeno" line so
  editing never shifts the page. Shared default: `PlotTextColor` red, `PlotNoteTextScaleFactor` 1.0. En dash:
  162 printed string literals across every stage and the 3N tools (docstrings/comments untouched, none used for
  matching), the dashboard's own strings, plus display-time conversion in `h()`, the doc viewer and Ispis. The
  "Novi objekt" fast action now says its OSZ step runs 4G (no separate geo step: `osz prefill` already calls the
  locality and kota finders, prefill.py:125-133). TopoDroid's "Extra speleo symbols" set (`symbols_extra`, the
  user's "speleo (2)" palette) is labelled **speleo 2**, shown by default, and a "Bez pravog znaka" filter lists
  what would arrive as an empty sign, a plain border or generic soil.
- **Result:** 743 tests green, doctor 0 fail. An Edge sweep over all 17 tabs and doc pages finds 0 em dashes; the
  five review fixes, the section order and the filters checked in the browser at the user's 1090 px width.
  Commits 995a10b, 829f7cc, c0473c7, 317b560, 5704ede.
- **Learned:** The user's "Nepoznat zahtjev." was a dashboard server started the day before: Python routes load at
  start, static files are read fresh, so a new page can call an API the old server lacks; restart after any
  server-side change. Mapping is by TopoDroid name, so any set maps; 9 speleo 2 symbols were already mapped but
  hidden by the default filter. Speleo 2 without a proper sign: 29 points, 10 lines, 10 areas.
- **Next:** The user picks targets for the speleo 2 symbols (an agent can draft a first pass); `/publish` the csx
  kit; close cSurvey and prime KORAK 0 on this machine.

### 2026-10-03 — 3N: predefined cSurvey settings, and the mapping page in the dashboard (agent) ✅

- **Did:** Traced where cSurvey keeps settings: file settings live in the `.csx` (`designproperties`), app settings
  in `HKCU\Software\Cepelabs\cSurvey`, read once at window start and written back on close
  (cEditTools.vb:154-201, frmMain2.vb:2678/2903). Built `csurvey_app_settings.py` + `csurvey-app-settings.json`
  (`apply`/`check`/`show`) and a new KORAK 0 launcher `csurvey_0_postavi_csurvey.bat` that primes the registry
  once per computer and refuses while `cSurveyPC.exe` runs; KORAK 2 now ends with `check` (warn only). First entry:
  pen smoothing **off** (`pens.smooting` = "0"). The user first asked for factor 0.01, then chose the toggle, which
  had been switched on by accident. `fix_imported_linetypes.py` gained `postimport.designproperties` (any scalar
  property as name → {type, value}). Then, on request, the **per-cave mapping**: `tdx_mapping.py` (merge/diff of
  the shared `tdx-mapping.json` and a cave's `tdx-mapping-objekt.json`), wired into KORAK 1 (tables reset per
  file) and KORAK 2 (rules per file); `make_signs_catalog.py` now also writes `tdx-mapping-catalog.json` with every
  glyph, and draws TopoDroid's lines and areas in their own colour, dash and effect; dashboard page *3N › Mapiranje
  simbola* (`gui/mapping.py`, `static/mapping.js`, `/api/mapping/<broj>`, `/api/mapping-catalog`) with a live
  centerline preview, colour pickers, sizes, import switches and a picture row per TopoDroid tool. Explainer
  [csurvey-settings.md](../stages/3N-nacrt/production/csurvey-settings.md); two decisions recorded; kit test
  that every sibling import of a shipped tool is shipped.
- **Result:** 743 tests green, doctor 0 fail. Live: `show`/`check` against this machine's registry; `apply`
  blocked correctly with cSurvey open (smoothing still on here). KORAK 1 on a real TopoDroid export with an
  override: 15 "OPASNO" labels in that cave, 0 in a second cave in the same batch. KORAK 2 on a cSurvey-saved
  file: blue polygon from the override, red stations from the default. The page was driven in Edge (edit, preview,
  dirty state, discard); saving to a real Drive folder was tested only against a temp folder. Nothing published.
- **Learned:** The workbench's export builds the json from scratch and silently drops `postimport` (red
  centerline included), which is backlogged and documented as a pitfall. The shipped centerline text scales (1.0 / 0.5)
  are cSurvey's own defaults, so smaller shot numbers had only ever been set by hand per file. In prod the
  dashboard finds 3N tools only via `CSX_TOOLS` (backlogged). `preprocess_tdx_csx.py` crashes on its "⚠" when
  stdout is a non-UTF-8 pipe (existing; backlogged).
- **Next:** Close cSurvey → `csurvey_app_settings.py apply`; `/publish` the csx kit (v1.6); name further
  settings to predefine as they come up.

### 2026-10-02 (evening) — 3N: entrance dimensions — feasibility on SB 1220 and SB 1103 (agent) ✅

- **Did:** opened [project 0005](../stages/3N-nacrt/projects/0005-entrance-dimensions/brief.md) (`research`). Traced how `_lt_fin.csx` encodes the entrance station, the station coordinates and the Borders walls, then wrote `findings/entrance_dims_proto.py`: entrance station from the trigpoint flag (else `decide_entrance`), passage axis from the in-cave shot at that station, a ray cast perpendicular to it in the plan and vertically in the profile against the Borders split into `B` sequences, nearest drawn wall per side, short fill bridge as fallback, a scan along the axis, a pit branch (two plan extents + footprint Feret), and a splay LRUD cross-check. Plots + JSON reports under `findings/`; board row; brief with the open rules.
- **Result:** SB 1220 (horizontal, entrance 4): width **0.64 m** (walls) vs 0.57 m (surveyor's left/right splays); height **1.49 m** = 0.69 m drawn floor + 0.81 m ceiling taken from a fill edge, flagged; the width scan shows the station is the narrowest point (0.64 → 0.79 inward, 3.2–3.7 on the drawn porch outward). SB 1103 (pit): 1.47 × 1.68 m plan opening at the station, no ceiling — correct. Not productionized; the user's rules come first.
- **Learned:** a Borders item's `<points data>` is several sub-paths split on the `B` flag (cPoints.vb:564); cSurvey strokes each one alone but **fills the item as one polygon with straight joins from each sequence's end to the next's start** (cItemFreeHandArea.vb:193-195). The "ceiling" over SB 1220's entrance in the screenshot is such a join, and the item's 15 m closing edge passes 5 cm above the station — hence "drawn wall first, bridge only if shorter than 5 m". Station `<t>` has a direct `<p d="0">`; the real profile distance is only in the `<tcon><p>` copies, so `nacrt_finish.read_stations` has `d=0` for every station and its profile-side sign witness compares against x = 0 (latent; the plan witness answered first on every cave so far). cSurvey's own per-shot splay-left/right/up/down fields are unset in our files; raw TopoDroid exports carry walls as `name="wall" outline="1"` lines.
- **Settled the same evening (user):** splays first — per direction the best-aligned splay within a 40° cone, an up splay with no down splay = station on the floor; walls as fallback at the narrowest point on the cave side of the station (the outward window caught SB 1220's converging porch); a pit = min × max extent of the splay cloud, Širina the smaller; one decimal (2026-10-03, after a first call for whole metres). Rerun: SB 1220 0.57 × 1.37 → **0,6 × 1,4**, SB 1103 1.08 × 1.71 → **1,1 × 1,7**. Recorded in `docs/design-decisions.md`; brief at `validation`.
- **Next:** caves with a vouched entrance size; then fold the measurement into `nacrt_finish.py` (fixing `read_stations` on the way) → `_dimenzije.json` → 4O `sirina_ulaza` / `visina_duljina_ulaza`.

### 2026-09-20 (evening) — 3N/4S: KORAK 3 shipped — the cSurvey route delivers a Nacrt (agent + delegated sessions) ✅

- **Did:** orchestrated five delegated sessions from project 0004's task prompts and reviewed each
  handoff here: T4 `nacrt_layout.py` (per-design scale ladder 1:100…1:500 incl. 1:250/1:400, one
  rung apart, Pareto-pruned menu), T1 `nacrt_finish.py` (entrance by two witnesses — highest
  station and TopoDroid's entrance sign — Dislivello, scale bar, compass, print options, sidecar),
  T2 `csurvey_headless.ps1` + `csurvey_driver.py` (recalc / print / dimensions, exit codes not
  stderr), T3 `cavedossier nacrt` (PyMuPDF composition onto the sastavnica page, template v1.0 in
  Microsoft Sans Serif, two-line cells, stubs, dimensions as first source), T5 the KORAK 3
  launcher (rescue renumbered to KORAK 9). Published prod v1.5 (+ `cavedossier_nacrt`) and csx kit
  v1.3; ran the chain on SB 1103 and SB 1256.
- **Result:** `SB_1103_nacrt.pdf` and `SB_1256_nacrt.pdf` delivered into their leaves; a 5 m bar
  measures 50 mm at 1:100. The second cave moved two rules (bar length settled by fixed point;
  Dislivello 1 m clear of the drawing) and left five constants untouched.
- **Learned:** cSurvey's `pvr` counts a symbol drawn above the entrance as cave — height/depth
  now come from the boundary wall or a shot; PowerShell 5.1 parses a BOM-less script in the ANSI
  codepage (an em dash is a syntax error); therion writes to stderr on every run here (`cavern`
  missing) and still succeeds; the kit's publish never sweeps old launcher names — archived the
  stale KORAK 3 rescue by hand.
- **Next:** second-machine check (backlog), then close project 0004.

---

### 2026-09-20 — 3N: Nacrt finishing explored, headless cSurvey proven (agent) ✅

- **Did:** opened [project 0004](../stages/3N-nacrt/projects/0004-nacrt-finishing/brief.md)
  on the manual steps that follow the `_lt` file (scale, compass, entrance, Dislivello,
  dimensions, print layout, PDF, plan+profile on one A4). Ground truth came from the user's
  own SB 1103 session: the raw `_lt` and cSurvey's autosave after the manual work differ in
  exactly the attributes to write (kept locally as `example/finishing/*_{raw,finished}.csx`,
  gitignored). Three read-only Explore digs into `cSurvey/` grounded compass/scale items, the
  Quota Drop value formula, the `<sms>` speleometrics and the print pipeline. Then probed the
  installed `C:\csurvey64\cSurveyPC.exe` from Windows PowerShell 5.1 via reflection and got the
  whole loop working with **no compiler and no source build**: `Load` → Friend
  `Calculate.Calculate(True)` → `SaveTo`, plus an unseen `frmPreview` whose `PrintDocument`
  prints plan and profile to "Microsoft Print to PDF" as files, no dialog
  (`findings/csurvey_headless_probe.ps1`, validated `info`/`recalc`/`print`). Wrote the
  automation matrix, the pipeline shape (Python XML finisher → PowerShell driver → PyMuPDF
  compositor) and five self-contained delegable tasks T1–T5; recorded the decision in the 3N
  roadmap log and corrected two reference docs.
- **Result:** every manual step except sketch correction is automatable: XML writes for
  entrance/quota/scale/compass/print options + `sharedsettings` quality, headless recalc for
  the dimensions (`l=10 pl=4 pvr=1 nvr=9 es=2` on SB 1103 — the `-9 m` the user read by hand),
  headless print for the PDF. Two hard limits confirmed and routed downstream: cSurvey centres
  the drawing with no offset (only asymmetric margins move it) and prints one design per sheet
  (compose with PyMuPDF). Nothing built yet — the user picks the task order.
- **Learned:** (1) `scalemode` in `_preview.*` is the scale combo **index** (1 = 1:100,
  2 = 1:200, 5 = 1:500), not the stale `ScaleModeEnum`; (2) render quality is
  `sharedsettings/preview.designquality`, not a preview attribute; (3) the "horizontal scale"
  the user adds is a Quota of type 6, not the `Scale=14` item; compass `m="1"` = Manual, and
  Auto prints `Nm <year>` whenever `nordcorrectionmode=0` and GPS is off; (4) profile design-Y
  is depth (Z positive downward), so "highest station" = min z among non-splay stations;
  (5) VB `WithEvents` fields hide behind `_name` backing fields; PowerShell variables are
  case-insensitive (`$Survey` vs `$survey` bit twice); the form needs `-STA`; DevExpress
  initialises headless without a licence prompt; (6) `csc.exe`/`vbc.exe` ship with every
  Windows .NET 4.x install if a compiled driver is ever preferred.
- **Next:** user picks from T1–T5 (suggested T4 scale chooser → T1 XML finisher → T2 driver →
  T3 compositor → T5 launcher); each is a paste-ready prompt in brief §3.3.

---

### 2026-09-19 — Codebase restructured around the pipeline (agent) ✅

- **Did:** (1) *The shape.* `features/` dissolved into **twelve stage folders**
  under `stages/`, labelled `<digit><letter>` — digit = position in the
  pipeline, letter = the Croatian name (`4O` = OSZ, `2B` = baza). Each owns its
  README, code (`src/cave_dossier/<sub>/`), tests, docs and templates. New root
  `prod/` holds the entire outward-facing surface (Drive launchers, the TDX kit,
  `drive-layout.md` pinning the `!!`-prefixed dirs and the crospeleo handshake).
  Workspace state (`config.yaml`, `.env`, `data/`, `runs/`, `sb-sync/`) moved to
  the repo root; `journal/` is the active log; `docs/design-decisions.md` stays
  whole at the root per the user's choice.
  (2) *Packaging.* One import namespace, many source roots, via an explicit
  `[tool.setuptools.package-dir]` map in `pyproject.toml`; `cave_dossier/__init__.py`
  deleted (PEP 420). `build_prod.py` FLATTENS `stages/*/src/cave_dossier/` into
  one `src/cave_dossier/` tree and ships a generated single-root pyproject, so
  the operator's unattended `pip install -e .` never meets the multi-root map.
  (3) *Anchor.* `core/paths.py` replaces `FEATURE_ROOT = parents[3]`:
  `workspace_root()` walks up for `.cavedossier-workspace` (one rule for dev and
  for `%LOCALAPPDATA%\CaveDossier\v<X>`), `repo_root()` is dev-only and `None`
  in prod, and package assets resolve as `Path(__file__).parent` so they travel
  with their code — ~20 constants reclassified across 9 modules.
  (4) *Doctor.* Rewritten around a new `pipeline.yaml` manifest, plus 14 tests
  of its own. (5) *TDX kit.* `prod/build_csx_kit.py` generates a self-contained
  operator kit instead of three `.bat` files hardcoding a path.
  (6) *Docs.* Twelve stage READMEs, root CLAUDE/README rewritten, ARCHITECTURE's
  part map + all five `<pre>` diagrams redrawn, both skills repointed.
- **Result:** ✅ merged to `main` and pushed. 361 tests (347 + 14 new), doctor
  **0 fail · 3 warn** — the same three historical-log warns as before the move.
  Live: `sb stats` reads the LIVE workbook (1458 rows), `geo locate 1220`,
  `people list` and `report` all resolve their workspace data. The prod bundle
  was extracted and `pip install -e .`'d in a scratch venv — the actual operator
  path — and every subpackage imported. 27 commits; a path-independent blob-set
  fingerprint held identical across all 17 move commits, and `git log --follow`
  still reaches pre-move history.
- **Learned:**
  - **`packages.find` with `where = [several roots]` is NOT a union.** setuptools
    reduces each root to its top-level name and `.update()`s them, so every root
    collides on `cave_dossier` and the LAST one silently wins: `pip install -e .`
    succeeds and `import cave_dossier.osz` then raises ModuleNotFoundError.
    Verified broken *and* verified that the explicit `package-dir` map works, both
    on setuptools 84.0.0, before committing to the layout. Worst possible failure
    shape — a wrong build, not an error.
  - **Every prod bundle v1.0–v1.4 shipped six stale `.egg-info` files** that the
    operator then pip-installed over. `BUNDLE_EXCLUDE_DIRS` never covered it.
  - **The three TDX `.bat` files have been inert on every machine but this one
    since handover** — they hardcode `C:\Users\Lovel.IZRK-LK-NB\...` *and* their
    own headers say they are copied out to operators. Making them portable is a
    repair, not a regression.
  - **The doctor would have lied.** Eight of its checks degraded to *silent
    no-ops* (`return`/`continue` on a missing input), and `/feature-dev` and
    `/wrap-up` both gate on its exit code — a clean exit 0 while checking
    nothing. Work counters with floors are the generic cure: "examined too
    little" is now itself a failure.
  - **git records renames for files, not directories** — four directory links
    survived the automated rewrite pointing at the old path, and one of them
    (`../../../../features/.../tools`) even produced an identical relpath, so the
    tool saw "no change" and skipped it. The doctor caught all four.
  - **The doctor's link regex scanned raw text**, so it read `[B11](M6)` inside
    a `<pre>` diagram — and `` `[X](Y)` `` inside a code span — as links, and
    reported them broken. GitHub parses markdown in neither, so both render
    literally; the false positive was ours. Fixed by blanking fenced blocks,
    code spans and raw `<pre>` before the link scan, with two regression tests.
    Caught by writing the backlog entry that warned about it.
  - The ignore rules guarded **745 files / 1.6 GB**, not the ~280 MB assumed;
    `git mv` never consults `.gitignore` for the destination, and the
    auto-commit hook's own `main`-only guard is the supported kill switch for a
    risky migration.
- **Next:** split `docs/commands.md`'s per-command sections into the stage
  READMEs (editorial, deliberately not mixed into the migration); publish the
  regenerated TDX kit with `--publish` and tell the operators once; `photos`
  mover still rides with M6; M2's archive-intake tail is still the open item.

### 2026-09-19 — 2.1e sastavnica: the Illustrator branch, designed and shipped in one session (agent) ✅

- **Did:** (1) *The branch.* ARCHITECTURE gained **§Two routes to the Nacrt** —
  route A (2.1a, cSurvey, ours) and route B (Adobe Illustrator: TDX → DXF/PDF →
  hand-drafted `.ai` → Nacrt PDF), diverging after TopoDroid and converging on
  the same archived artifact, so everything downstream stays route-blind. New
  **part 2.1e** + **bridge B13**, wired into the overview diagram, the
  part→bridge table, Map 3, the chains list and the glossary. Route B is not
  hypothetical: `!!!Digitalizacija` on the Drive *is* that workshop
  (`!SUE_sastavnica.ai`, `!Alati za digitalizaciju.ai`, two Illustrator
  manuals, and `!!!UPUTE.txt` telling drafters to use them).
  (2) *The template.* The user dropped `!SUE_sastavnica.pdf` in the repo root;
  it now lives in `sastavnica-template/templates/`. Measured it rather than
  guessing: 1 page A4, no form fields, logo = 59 vector paths, one embedded
  MyriadPro **subset**, block 251.58 × 100.36 pt at the top-left, five 20.08 pt
  rows, 15 cells whose rects come from the block's own stroke operators.
  `tools/inspect_sastavnica.py` re-derives that table from any future export.
  (3) *The blank.* `tools/build_blank.py` strips the 15 example values by
  **content-stream surgery** — drop every `Tj`/`TJ` issued under the value
  colour, keep the positioning — because labels and values are separable by
  fill colour alone (`#5e6161` @5 pt vs `#030505` @8–10 pt) and the subset's
  custom encoding makes extracted text unusable (`Broj plo?ice`).
  (4) *The module.* `sastavnica/` (addresses · render · fonts · prefill ·
  models) + `cavedossier sastavnica <broj>` with `--offline/--local/--force`,
  31 tests. (5) *Prod.* Published as **v1.4** beside the other two launchers.
- **Result:** Shipped and validated live. 347 tests green, doctor clean.
  SB 1220 (a cave already mid-digitization, DXF in its leaf) and SB 811 both
  delivered; the v1.4 launcher was validated by a **clean install from the
  published Drive folder**, not from the staged copy. Nine of fifteen cells
  fill from SB alone, fourteen once the cave's zapisnik is filled.
- **Learned:**
  - **A PDF can carry a second, invisible copy of itself.** The template was
    exported with *Preserve Illustrator Editing Capabilities*, so the page held
    the whole `.ai` under `/PieceInfo` — 80 % of the file. Every PDF *viewer*
    renders the page content; **Illustrator prefers the payload**. The first
    delivered sastavnica was therefore correct in Acrobat and showed the
    TEMPLATE's example values in the one application it exists for. The user
    caught it; `build_blank.py` now drops `/PieceInfo`, the stale `/Thumb`
    (which also still pictured the old values) and the XMP packet — 226 KB →
    45 KB. Generalisable: when a generated document is meant to be *opened* in
    its authoring application, check what that application actually reads.
    Note it only surfaced because the user opened rather than placed it —
    File > Place uses the page content and would have looked fine.
  - **PyMuPDF redaction cannot strip these values.** It removes any glyph whose
    box intersects the rect, and the 10 pt value boxes overlap the 5 pt labels
    above them: `HTRS koordinate:` came back as `HTRS koordin`. Measured, then
    abandoned for the stream walk.
  - **Myriad Pro is on every machine that matters.** It ships inside the
    Illustrator install (`Support Files/Required/Fonts/MyriadPro-Regular.otf`),
    which is exactly the population this branch serves — so the font is
    *found*, never bundled (it is licensed with Illustrator). With it the
    computed widths reproduce the authored ones exactly (`339823 5037995`
    68.81/68.81 pt), which is what proved the whole geometry model.
  - **The authored example is the spec.** Its hand-chosen 10/9/8 pt sizes are
    shrink-to-fit done by hand; its abbreviated names are a rule. Printing
    `Dario Maršanić, Matija Vrkić, Tatjana Ilić` shrank Ekipa to 6.25 pt where
    `D. Maršanić, M. Vrkić, T. Ilić` sits at 9.5. Also: kota rounded to whole
    metres, Dubina signed downward, a `0` dimension treated as "not surveyed
    yet" rather than printed as `0 m`.
  - **"Refuse on collision" needed a stamp to be usable.** The literal rule
    would refuse every ordinary re-run, so the delivered PDF carries a metadata
    stamp and only an *unstamped* file is refused — and since an Illustrator
    re-save replaces the producer, the same one rule protects a sastavnica the
    drafter has already edited.
  - **A new pipeline branch does not imply a new feature folder.** `sastavnica/`
    reads SB, the intake leaf, the OSZ and the geo finders; a separate feature
    could not import any of that (artifacts, never imports), so it is a module
    beside `osz/` and `georef/`.
  - **Pre-existing bug, found by the new tool's output:** `core/people.py`
    treated the conjunction "i" as merely word-bounded, so it matched the
    *initial* of every author whose first name starts with I — `I. Dujmović`
    split into `. Dujmović`. That fed the izjava gates and `osz backfill`, not
    just this tool. A conjunction now has to stand between spaces; regression
    test in `tests/test_people.py`.
- **Next:** decide whether the sastavnica's Lokacija should keep the OSZ's
  geo-admin-wins Najbliže mjesto (SB 811 prints *Grižane-Belgrad* where SB says
  *Potkobiljak*) or take SB's wording as a nacrt-only exception; then let a real
  drafter run v1.4 and see what the fifteen cells still get wrong.

---

### 2026-09-02 (later) — `osz fetch` → `osz backfill`, and the M6 delivery step designed (agent) ✅

- **Did:** (1) *Rename*: `osz fetch` never fetched anything — it reads a filled
  zapisnik and proposes SB updates — so it became **`cavedossier osz backfill
  <broj>`**, the exact mirror of `osz prefill`, matching the module that always
  was `osz/backfill.py` and the CSV that always was `dopune-sb-iz-osz.csv`.
  Applied to `cli.py` (parser, dispatch, `cmd_osz_fetch` → `cmd_osz_backfill`,
  help text), the `osz/backfill.py` + `osz/reader.py` docstrings, README,
  `_INDEX`, design-decisions (incl. the section heading + its TOC anchor),
  ARCHITECTURE (2.1b row, B7 row, and the B7 box inside the ASCII bridge
  diagram), STATUS, and `tests/test_osz_fetch.py` → `test_osz_backfill.py`.
  No alias: the old name now errors and names the replacement. SESSIONS left
  verbatim (chronology), the rename recorded in the decision record instead.
  (2) *Designed M6 delivery* — the step the M6 plan never had — as
  [docs/m6-delivery-design.md](../stages/6P-predaja/docs/m6-delivery-design.md): `cavedossier
  deliver <Redni broj>`, dry-run by default, six steps (OSZ completeness gate →
  `/` filler → files present and nameable → allocate the katastarski broj →
  printed approval → apply: rename, file into the three archive dirs, leaf into
  `Arhiva`, SB write-back). Registered in `_INDEX`, ARCHITECTURE B11 and the
  STATUS M6 row; the five open questions went to STATUS "Waiting on user".
- **Result:** rename shipped and green — 300 passed / 5 skipped,
  `pipeline_doctor` 0 fail (3 pre-existing WARNs in the other feature). The
  delivery design is **paper only, nothing built**; it deliberately names its
  own blockers rather than pretending M6 is a single sitting. Fixed a stale
  STATUS claim the rename exposed: the 2.1b row still said "reading filled
  zapisnici back" was M4's unbuilt half, three days after it shipped.
- **Learned:** (all four from measuring the live workbook/Drive, not from docs)
  - **Writing only the katastarski broj would put a row in two Power Query
    views at once.** *Istraženi* is `[Katastarski broj SUE] <> null`, *Za
    istražit* is `Napomena` containing `za istražit` — independent filters.
    0 of 885 numbered rows currently hold a queue flag, i.e. the operator
    clears it by hand today and `deliver` would be the first tool to break that
    invariant. Clearing the flag is part of the same write, not a follow-up.
  - **`Katastarski broj SUE` is dense**: ints 1…885, 885 rows filled, zero gaps
    and zero duplicates. So `max + 1` is the next number *and* `max == count`
    is a free corruption check — a mismatch means someone else's allocation is
    half-finished, which is a refusal, not a guess. SB is shared, so `max` must
    be re-read inside the same COM session as the write.
  - **4 of the 11 obligatory OSZ fields are unreadable today.** Podrijetlo
    imena, Vrsta objekta, Hidrogeološka funkcija and Hidrološka karakteristika
    are *checkbox groups*: none is in `osz/addresses.py:V10`, and
    `reader.read_osz_content()` returns a flat tuple of ticked labels with no
    group membership, so "is Vrsta objekta answered?" is unanswerable. The
    group→labels manifest (the "CroSpeleo-field reader") is the hard blocker
    before any completeness gate can exist.
  - **The `/` filler has an ordering trap.** Filling unused optional fields
    with `/` must happen *after* the gate, or the filler satisfies the very
    check meant to catch an unfinished zapisnik; and `/` must join
    `reader.py`'s placeholder markers, or `osz backfill` starts proposing `/`
    into SB cells and a re-delivery reads a filled document where there is
    none.
  - Archive conventions confirmed by looking: `!!Nacrti/<broj>.pdf` (927 files,
    3-digit padded), `!!Osnovni zapisnici/<broj>.docx` (611), `!!Fotografije
    ulaza/<broj>_<Ime>_<Autor>.jpg` — stated verbatim in that folder's own
    `!!!UPUTE.txt` — and `!!!Digitalizacija/Arhiva` flat with 451 loose entries.
- **Next:** answer the five delivery questions, then build the checkbox-group
  manifest (M4 tail) — it unblocks both the CroSpeleo fetcher and the delivery
  gate. A useful intermediate is `deliver` **gate-only** (dry run, `--apply`
  refused) once that and `Source.OSZ` gathering land, so the gate is exercised
  before any write exists.

---

### 2026-09-02 — prod launchers on the Drive, v1.0 → v1.3 in one evening (agent) ✅

- **Did:** (1) *First productionization slice* (ARCHITECTURE §Dev vs prod):
  `tools/build_prod.py --version X.Y --publish` + `tools/prod_templates/`
  (launcher.bat / bootstrap.ps1 / PROCITAJ_ME.txt) generate versioned
  double-click launchers for `osz prefill` and `photos process` in the
  dedicated Drive folder `!!!Digitalizacija/SurveyScraper5/` (user-chosen
  layout: launchers + `v<X>/` bundle.zip+bootstrap + `podaci/geo/` cloud copy
  ~280 MB + `_arhiva/` + VERZIJE.txt publish log). First double-click
  self-installs to `%LOCALAPPDATA%\CaveDossier\v<X>` — guided Python 3.11+
  check, venv + pip extras, geo robocopy, `.env` generated with
  `LOCAL_DRIVE_ROOT` derived by probing upward for the SB workbook.
  (2) *Three same-evening iterations driven by the user's real first runs*:
  v1.1 per-run logs (`%LOCALAPPDATA%\CaveDossier\logs\`, tee of every stream
  incl. setup/pip) + Consolas-20 console font via `SetCurrentConsoleFontEx`;
  v1.2 operator-side karta (setup installs `[karta]` + Chromium, shared
  georef login injected at build time from dev `.env`) + PROCITAJ_ME in real
  Croatian (UTF-8 BOM); v1.3 waiting snake `~~o>` (async-polled
  `ReadLineAsync` runner) + `PYTHONUNBUFFERED=1`. (3) *Two prefill fixes*:
  playwright-probe note naming the dev step instead of a Python import error,
  and `_karta_newly_embedded` — "unchanged" no longer leaves an old document
  holding the placeholder when this run has an excerpt to embed. Tests
  197→305 (build_prod suite + embed regression).
- **Result:** v1.3 live on the Drive; every version validated end-to-end on
  this machine as the operator (photos 1220 dry-run; prefill 1320 and 1087 —
  1087's excerpt fetched from georef.hr *by the prod install itself* and
  embedded on re-run). User ran v1.0 for real on 1087; each complaint became
  the next version within the hour.
- **Learned:** (1) Redirecting a Python CLI's streams (for logging) flips it
  to block buffering — v1.1 silently broke live output, and the user's
  "nothing is going on" was that, not just a missing spinner;
  `PYTHONUNBUFFERED=1` is part of any tee-style runner. (2) A conhost window
  that opens with a raster font both shrinks text and mangles UTF-8 glyphs —
  one `SetCurrentConsoleFontEx` call fixes both. (3) `_content_unchanged`
  compared text cells only, so an excerpt arriving after first delivery left
  the doc "netaknut" with the 1.5 KB placeholder — found only because live
  validation re-ran a real cave. (4) PS 5.1 + `$ErrorActionPreference=Stop`
  turns redirected native stderr into terminating NativeCommandError — the
  logging runner must run at EA Continue. (5) The 1087 first run delivered
  into `SB_1087_Božur_Frustuck` — that folder carried the wrong prefix for a
  *different* cave (config `intake.new_entries` knew it); user corrected the
  folder, prefill then created the proper leaf.
- **Next:** test the launchers on a second (non-dev) computer — the logs dir
  is built for exactly that; backlog holds bundled-runtime / wheel-cache /
  update-notice / old-install-cleanup ideas when friction shows up.

### 2026-09-01 — 2.1d entrance-photo processor + queue pull (agent) ✅

- **Did:** (1) *`photos/process.py` + `cavedossier photos process <Redni broj>`* —
  the standing 2.1d step: a cave's raw photos out of its `SB_<broj>_…` intake leaf
  into downsized `SB_<broj>_<Ime objekta>_<Autor>_<n>.jpg` **copies** beside the
  originals (config `photos:` targets, 1920 px / 1.5 MB; `--long-edge`,
  `--max-bytes`, `--author`, `--from`, `--osz`, `--overwrite`, `--dry-run`). Author
  read from the OSZ cell *Autor fotografije ulaza* and converted to the archive's
  filename spelling (`Lovel Kukuljan` → `LKukuljan` — no dot, unlike SB's
  `L.Kukuljan`); several people join with `-`, a missing author drops the component.
  (2) *`photos pull-staged <broj>`* — MOVES a cave's photos out of the
  `…za istražit` queue into its intake leaf, creating the leaf when the cave has
  none (`prefill.intake_folder_name`, made public and now shared); every `photos
  process` exit ends with a queue check that prints this command. (3) *`STATS.png`
  ignore list* — `photos.ignore_filenames` in config.yaml (fnmatch patterns),
  matches listed as skipped, removed before the numbering. (4) *Shared
  `intake.find_cave_leaf`*, replacing prefill's private copy. (5) *Fixed
  `locate_filled_osz`*: `backfill._pick_docx` and `prefill._find_old_osz` had
  drifted apart — unified into `backfill.pick_osz_docx`. (6) *`[photos]` extra*.
  290 tests (was 224), doctor 0 fail.
- **Result:** Live end to end. SB 1238: 6.92 MB / 3468×4624 → 1.23 MB / 1440×1920,
  the same result as the manual FastStone "resize to screen size". SB 1250: OSZ
  author `Renata Jerković` → `RJerković`, STATS.png skipped. SB 811 full loop:
  4 queued photos pulled in, queue emptied for that cave, processed to
  `SB_811_Possibile Grotta_1..4.jpg`. `photos match-queued` is retired (its sweep
  is finished) but kept; the mover into `!!Fotografije ulaza` under the katastarski
  broj is still the open last step of 2.1d.
- **Learned:**
  - **The fetcher went blind on exactly the leaves prefill had touched.** A
    migrated leaf holds both `SB_<broj>_OSZ.docx` and prefill's own
    `<ime>_stari_<datum>.docx` backup. `prefill._find_old_osz` excluded that
    marker and preferred the canonical name; `backfill._pick_docx` did neither, so
    every such leaf read as "no unambiguous OSZ" — affecting `osz fetch`, not just
    the new command. Two functions answering the same question is the bug; one
    (`pick_osz_docx`) is the fix.
  - **A locator's notes ARE the answer.** Taking only `.path` and discarding
    `location.notes` turned "two candidates, pick one" into a flat, wrong "no OSZ".
    Anything consuming that API has to print them.
  - **Re-encoding an already-small JPEG GROWS it.** SB 1250's phone photos
    (900×1600, already compressed) went 0.25 MB → 0.35 MB at quality 92, plus a
    generation of loss. A JPEG within both the pixel target and the size budget is
    now copied byte-for-byte.
  - **A leaf cannot tell you what is missing from it.** SB 811 processed
    "successfully" with nothing to do while four entrance photos sat in the queue —
    the worst answer, because it looks like success. Hence the queue check on
    *every* exit, the empty ones most of all.
  - **The `SB_<broj>_` prefix collides with itself.** It is what marks a queued
    photo, and also what `source_photos` reads as "already my output" — so pulled
    photos must lose it, or the next `process` cannot see them.
  - **Dry-run-by-default is not free.** It protects files a command CHANGES;
    `photos process` only adds (originals byte-for-byte, existing copies skipped),
    so `--apply` was friction with no safety behind it (user). `pull-staged`, which
    moves files, keeps the guard.
- **Next:** the 2.1d **mover** — file the processed copies into `!!Fotografije
  ulaza` and swap `SB_<Redni broj>` for the katastarski broj (rides with M6, since
  that number only exists then). Before that, settle the output resolution: the
  copies exist precisely so 1920 px stays revisable.

---

### 2026-08-30 (late evening) — People registry + statement gates (agent) ✅

- **Did:** (1) *`people/` package* (crospeleo ports, PORTING.md rows) —
  `registry.py` (design port of `crospeleo_registry` + the alias *generator*:
  aliases DERIVED at load from full "First Last" names with collision
  detection, curated `aliases` win, `(SOV)`-bracket strip-retry, exact-key
  resolution only), `name_resolver.py` (near-verbatim; NEW dual tokenization so
  the hyphen in `SKapidžić-Antolič` is a name joiner), `statements.py`
  (statement_checker restructured: stems go through `archive/izjave.py` so the
  SCOPE survives; per-person `PersonStatementStatus`). (2) *Committed registry*
  `data/people/registry.json` — 132 people seeded from the 133 real izjave
  (gitignore exception à la crospeleo `curated/`); curated aliases added live:
  `S.Antolič`→`SKapidžić-Antolič`, `R.Reš`→`RResch`; `V.Malnar` first
  `deceased: true` (exempt — no blocker/warning/listing). (3) *Gates* — izjave
  got their own gather step (`Source.STATEMENTS`; the dir is shared, so no
  waiting on archive intake): gate 1 blocks per author, registry- and
  scope-aware (scoped-elsewhere is its own blocker message); NEW gate-2
  per-person warnings (missing izjava for recorder/team; `UNKNOWN_PERSON` for
  names the registry can't resolve). (4) *Author-vs-finder criterion (user)* —
  in `Autori nacrta ili izvor` only `N.Surname` marks a survey author
  (`is_author_shorthand`); finders are fully exempt. (5) *CLI* —
  `people list` / `people check` (audit + `runs/people/statements-index.json`
  snapshot; caves + exploration years shown, sorted newest-first); `report`
  runs the statements enrich with an `Osobe · izjave` block. Tests 183 → 198.
- **Result:** Live `people check`: 133 izjave all linked, 0 orphans, 0 registry
  people missing statements; unresolved SB authors 125 → 28 (criterion) → 24
  (aliases + deceased), year-sorted so the chase-able top is F.Karabaić 2026 /
  N.Grozić 2025 and the hard tail is the 2000-era SG caves. Konglomeratača
  (SUE 570) report exercises the whole path (A.Lipovac → registry → universal
  izjava → gate 1 pass).
- **Learned:** (a) The izjava convention makes the hyphen load-bearing, so the
  ported variant algorithm needed keys over BOTH tokenizations — crospeleo's
  own resolver would miss `S.Kapidžić-Antolič` vs `SKapidžić-Antolič`.
  (b) The single spelling criterion (`N.Surname` = author, else finder) beats
  any scraping heuristic: it cut the unresolved list 125 → 28 with zero manual
  triage. (c) Statements can gate BEFORE archive intake because the izjave dir
  is flat and shared — modeling that as its own `Source` kept "not checked
  yet" honest for the rest of `Source.ARCHIVE`. (d) Deceased authors are a
  registry fact (`deceased: true`), not a warning to re-triage every run.
- **Next:** work the 24-name worklist (add registry entries / upgrade token
  names to full "First Last"); then the M2 tail — per-cave archive intake
  (`drive_resolver` port).

### 2026-08-30 (evening) — 2.1b prefill slice: geo finders + OSZ writer + `osz prefill` (agent) ✅

- **Did:** (1) *`geo/` package* — locality finder ported from crospeleo
  `locality/` (RGI WFS client + NEW offline fallback over a locally provisioned
  `rgi_named_places.gpkg`, DGU admin point-in-polygon simplified to one PIP over
  `naselja.gpkg`, toponym matcher verbatim, enricher restructured into an SB-wins
  synthesizer) + NEW elevation finder over the open INSPIRE EL-COV DMV grid
  (pyproj 3765→3045, lazy ~34 MB tiles, nodata rescue ±2 cells + neighbour tile)
  + `geo fetch-data` (RGI paged WFS → 125,731 places; admin boundaries
  stream-parsed from the 600 MB INSPIRE AU GML with lxml `huge_tree`, 21/556/6759
  units). (2) *`osz/` package* — writer with make_mockup's primitives + NEW
  `embed_png`; `fill_plain` REWRITTEN to use each cell's own paragraph-mark rPr
  (user caught Arial-12-everywhere; template stores Arial 20 bold etc. on the
  mark); versioned v10 address map; prefill orchestrator with `prefill.json`
  sidecar + `dopune-sb.csv` review list, fail-soft Drive delivery. (3) *CLI* —
  `geo fetch-data/locate/kota`, `osz prefill`, `--offline` everywhere; extras
  `[geo]` new, `[osz]`→lxml. (4) *2.1c format change* — excerpt now landscape
  5:4 / ~1.5 km half-height (was 1:1 / ~2.5 km); `refresh_reason` self-heals
  hand-managed collections (wrong aspect, deleted/mangled CSV rows, Excel-stripped
  padding). (5) *Field rules (user)* — SB wins + 10 m kota tolerance; LiDAR-named
  caves ⇒ Izvor koordinata + Izvor kote = "LiDAR", others ⇒ GPS default;
  Katastarski broj / Duljina / Dubina / Datum istraživanja never prefilled.
  Tests 135 → 183, all green.
- **Result:** Live: 651/764/1320 prefilled, delivered to
  `!!!Digitalizacija/Osnovni speleološki zapisnik`, Word-verified (81 controls,
  correct fonts, embedded 5:4 excerpt); 24-cave stratified sweep — admin fields
  24/24 plausible, Δkota ≤5 m for 20/24 (two Δ30 are honest steep-terrain
  cases, correctly warned). Fully offline run produces a complete document.
- **Learned:** (a) The v10 template stores every empty value cell's intended
  style on the paragraph mark (`pPr/rPr`) — copying a sibling's run style (the
  make_mockup way) flattens everything. (b) GDAL's GML driver drops INSPIRE AU's
  level (xlink:title attribute) AND names (nested `gn:text`) — hand parsing was
  the only way; the archive is one 600 MB line needing lxml `huge_tree`.
  (c) EL-COV tiles are EPSG:3045 with real nodata holes; tile extents overlap,
  and the neighbour tile often has the missing value. (d) SB's Najbliže mjesto
  is routinely a *zaselak* — validating only against official DGU naselja
  false-alarmed 10/24; RGI's zaselak-typed points close the gap. (e) The Drive
  delivery dirs are hand-managed: Excel strips `0651`→`651` in the CSV, people
  delete PNGs — every staleness check must live in the tool. (f) georef.hr's
  elevation is nowhere in its record; the open DMV grid was the right source
  (DMR1 is registered-WMS visualization only).
- **Next:** (1) collect the first filled zapisnici → the M4 fetcher half
  (`w:sdt` + Docs text parsers); (2) batch prefill over the Za istražit queue;
  (3) sat-sync list 3 corrections + the `Najbliže mjesto` default question are
  still open from earlier sessions.

### 2026-08-30 — isječak karte (2.1c / M3) shipped + `SB_` prefix convention (agent) ✅

- **Did:** (1) *Port* — `cave_dossier/georef/` from crospeleo-automation
  (`models` · `selectors` · `client` · `flows` near-verbatim with every timing
  calibration kept; `artifacts` relaid to gitignored `runs/georef/<padded>/`;
  `worker` new) + `config/selectors.yaml`; all logged in docs/PORTING.md.
  (2) *CLI* — `cavedossier karta <Redni broj>` (`--debug` headed, `--force`
  refresh): SB row → HTRS96 → georef.hr point → record copy → marker-centered
  TK25 crop → delivery to the shared `!!Isječci karte` Drive folder as
  `SB_<4-digit padded broj>.png` plus an upserted row in `!georef_zapisi.csv`
  (comma/CRLF/BOM, same dialect as `sat sync`). (3) *Live validation* — caves
  764 (Piccolo Bertarelli) and 651 (Jama na Globoko) end to end, all three CLI
  paths (fetch / skip-if-collected / unknown broj). (4) *Quality* — capture
  window raised to 2560×1600 (the crop is 1:1 screen pixels, so window size IS
  resolution) with a 1 MB budget: truecolor → 256-color palette → 15 % downscale
  as last resort; a reserved palette slot keeps the red pin from being quantized
  away. (5) *`SB_` convention* (user, 2026-08-30) — shared matcher now proposes
  `SB_<broj>_…`, treats bare `<broj>_` as a one-time upgrade and `SB_<broj>_` as
  the fixed point; migrated in place: 2 excerpts, 34 intake folders
  (`intake map --apply`), 62 staged photos (`photos match-queued --apply`), all
  idempotent on re-run. Tests 124 → 135.
- **Result:** 2.1c operational. Excerpts are 1017×1017 at ~880 KB with a clearly
  red pin (verified visually); `!georef_zapisi.csv` carries both validation
  records. One bug found by the live run (missing `deliver` export) — fixed, the
  captured run was delivered from persisted artifacts without re-hitting the
  site. Limits: SANDBOX workbook lags live SB (banner warns); headed `--debug`
  clamps the window to the display, so full-res captures are headless-only.
- **Learned:**
  - **Every georef.hr save allocates a new server-side point ID** (321725→321732
    across the test runs) — the flow validates coordinates, not identity. Re-runs
    litter the registry a little; same behavior crospeleo has always had.
  - **PNG-24 was the resolution bottleneck, not the site**: the TK25 scan
    compresses poorly in truecolor (527 px ≈ 668 KB) but quantizes almost for
    free — palette PNG is what buys 1017 px under 1 MB. The catch: median-cut
    spends no palette entry on a few hundred pin pixels, so the marker came out
    green-grey until a slot was reserved for it.
  - **`Image.quantize` + a reserved index** is a clean pattern for "compress the
    map, never lose the overlay" — worth reusing for any future map artifact.
  - The Drive folder URL the user shares resolves via `get_file_metadata` to a
    name that already exists under `LOCAL_DRIVE_ROOT` — no Google API needed at
    runtime, consistent with the no-API rule.
- **Next:** wire `Isječak karte` / `Georef zapis` presence into the CroSpeleo
  gate rules (they still report *not checked yet*); a `karta --missing` batch
  sweep; decide `Jama Petrci` (new intake leaf, closest *Jama kod Petrci* 1043 —
  user says leave as is for now).

### 2026-08-29 — satellite hub (part 2.2b): Liburnija ↔ SB, end to end (agent) ✅

- **Did:** turned the read-only Liburnija bridge into a real two-way hub.
  (1) *Design* — [docs/sb-liburnija-hub.md](../stages/2B-baza/docs/sb-liburnija-hub.md): the
  four-state candidate lifecycle (`provjereno` × `speleo_obj`), the crossing rule,
  per-stage field ownership, ranked join keys with measured thresholds, and the
  write-back transport options. (2) *Code* — new `cave_dossier/satellites/`
  (`model` · `liburnija` · `resolver` · `sync`, ~900 lines) and
  `cavedossier sat sync [--coords] [--out [DIR]] [--limit N]`; `intake/liburnija.py`
  reduced to a thin slice over the same reader so intake and sync cannot disagree.
  (3) *Run* — generated the lists, user pasted 126 rows into `Svi objekti`
  (1313–1438) and added 7 synonyms; re-ran to verify. (4) *Docs* — ARCHITECTURE.md
  now shows 2.2 REGISTRY with 2.2a SB / 2.2b satellites in the schema and the part
  map; `sb-satellite-tables.md` gained the Kristal key and the candidate stage;
  new `sb-sync/` output tree (gitignored, README tracked).
- **Result:** operational and **idempotent** — the re-run after the paste reports
  0 rows to add, 0 synonyms, 0 conflicts, 196 linked. Every pasted cell matches the
  generated CSV bar three deliberate capitalisations; no duplicate Redni broj, no
  gaps, no column shift. 41 satellite tests (122 total) green. Still open: 30 sheet
  corrections and 2 photo questions, both for the user to carry out by hand.
- **Learned:**
  - **The satellite's own row number is a trap, but the number written *into SB* is
    not.** `LiDAR Kristal N` as `Ime objekta` or `Sinonimi` gave 56 links with **zero**
    disagreements against the plaque key. Making it a rule at row creation converts a
    forbidden key into a hard one — which is why `sat sync` now also proposes adding
    the synonym to rows that link only by coordinates or name.
  - **Coordinate proximity is much weaker than it looks here.** True pairs run to
    12.3 m (median 0.9), but 54 sheet points sit within 15 m of another point. A naive
    30 m scan proposed 17 links of which 11 were nonsense. What made it usable: only
    confirmed caves are eligible to match, a 5 m auto band, and `EXACT_MATCH_M = 1.0`
    — a row on the same point *is* that row, whatever else is near.
  - **Idempotency is the real test of a sync, and it failed twice.** `confirmed_new`
    (a human override saying "this is a new cave") suppressed matching permanently, so
    after the paste the tool proposed the same row again; and a 0.0 m match with an
    11 m runner-up was called ambiguous by a flat radius. Both fixed by the exact-match
    rule; both now regression-tested as propose → paste → re-run finds nothing.
  - **`Link Zapisnik` is not "has a zapisnik"** (user) — it records only whether a
    *digital* copy is on file, and every *Istraženi* object has one analog or digital.
    Reading its absence as absence raised false findings; the SUE number is the signal.
  - **Excel-facing files need three things or they are useless:** every column in the
    workbook's own order (a tidy subset cannot be pasted into a table), a BOM (else
    Windows Excel reads UTF-8 as the local codepage and every č/š/ž breaks), and
    newlines written through untranslated (`write_text` turned CRLF into CR-CRLF and
    126 rows parsed back as 253 — invisible in an editor).
  - **The gap was two orders of magnitude bigger than the folder-driven pass found.**
    That pass saw one missing row (*Jamorinke*) because it only looked at folders that
    already held data; a sheet-driven pass found 126.
  - `sList` on this machine is `,` despite an hr-HR locale, so comma CSV splits into
    columns correctly. On a `;` machine the same file lands in one column.
- **Next:** apply the 30 sheet corrections and answer the 2 photo questions, then
  point the same protocol at `Literatura` (45 rows — the cheap one) to prove it
  generalises before touching `Katastar RH`.

### 2026-08-25 — OSZ v10 shipped to recorders + SB v3.0 adopted, M1 closed (agent) ✅

- **Did:** (1) *Google Docs compatibility* — traced the reported corruption to
  Word content controls: Docs drops every `w:sdt`, leaving the raw `Wingdings 2`
  glyph where a checkbox was and turning placeholders into real grey text, plus a
  floating table (`w:tblpPr`) that shifted page breaks. Wrote
  `tools/flatten_for_gdocs.py` (66 checkboxes → `[ ]`, 15 controls → `⟨ … ⟩` hints,
  table un-anchored, embedded fonts dropped, footer line pointing at the Word
  original) and `tools/check_gdocs_roundtrip.py` (diffs checkbox/hint counts, table
  geometry, all 48 labels, run fragmentation). Result: 4.5 MB → 30 KB, 4 pages.
  (2) *Hints de-styled* after user feedback — no grey, no italic, because without a
  control nothing resets formatting and the answer inherits whatever the hint wears;
  the flattener became idempotent so the hand-edited variant is fixed in place.
  (3) *Template locking* — `tools/lock_template.py` produces
  `templates/Zapisnik_OSZ_v10.dotx` (48 KB): Word-template part type, all 81 controls
  `sdtLocked`, read-only-recommended, fonts stripped. (4) *SB v3.0* — found
  `!Speleo_baza_SUE_v3.0.xlsm` on Drive, verified the restructure, repointed
  `config.yaml` / `.env` / `safe_io`, refreshed the sandbox. (5) STATUS: M1 closed,
  M2 drafted. (6) Distribution package assembled; user distributed it.
- **Result:** template shipped in both variants. SB v3.0 parses unchanged — header
  autodetect still lands on row 2, 1301 data rows (was 1117), 24 columns (GK pair
  dropped), every column `config.yaml` names still present, 7 tests green. Shipped
  one wrong lock first: `documentProtection edit="forms"` looked right but makes 27 of
  31 fillable cells read-only (only 4 are content controls) — user caught it while
  filling, removed. Never verified: Drive's handling of `.dotx` (expected to skip
  Office-editing mode), and the Google-Docs round-trip itself — the upload path
  through the MCP corrupts a 45 KB base64 payload, so the checker script exists but
  has not been run against a real Google export.
- **Learned:** (1) Google Docs edits `.docx` **in place** from Drive, so the only
  real lock on a shared template is a Viewer permission — `documentProtection`,
  `writeProtection` and Mark-as-Final are all silently ignored on import; a `/copy`
  link on a native Google Doc is the clean pattern for Docs users. (2) A plain-text
  content control may not contain a second `w:p` — Word rejects the file as corrupt
  even with `multiLine="1"`; use `<w:br/>`. Duplicated `w14:paraId` breaks it the same
  way. (3) `wdFormatXMLTemplate` is **14**, not 13 (13 = macro-enabled document) —
  saving with 13 under a `.dotx` name produces a file Word refuses to open. (4) Word's
  own *Save As → Word Template* reproduces the distributed `.dotx` exactly (52 KB,
  81 controls, all field types fillable), so the whole deploy loop can be script-free
  once *Embed fonts in the file* is unticked in the master — 4453 KB → 52 KB. (5) SB
  v3.0 flags 185 queue rows as `za istražit, …` but the old Broj is **optional** in
  that string (`Ponor Gotovž`: `za istražit, detalji u literaturi`), so the queue
  reader must not require it.
- **Next:** M2 — dossier model + `report` command, and a queue reader over the v3.0
  Napomena flag. Collect 2–3 filled zapisnici (one Word, one Docs) as parser fixtures
  before M4; run `check_gdocs_roundtrip.py` against a real Google export when the
  first Docs-filled zapisnik arrives.

### 2026-08-23 — project renamed SurveyScraper4 → SurveyScraper5 (agent) ✅

- **Did:** repo-wide rename (SurveyScraper was already at v4; the superapp is v5).
  36 occurrences in 14 tracked files (`CLAUDE/README/ARCHITECTURE/STATUS`, glossary,
  wrap-up skill, SETUP_PROMPT, cave-dossier docstrings/pyproject, csx `.bat` TOOLS
  paths); `git mv` of the workspace file; `.env` sandbox path made **relative to the
  feature root** (config.py resolves it — rename-proof from now on); TDX-folder bat
  copies re-synced; Claude memory files updated. 7 tests + `sb stats` re-verified.
- **Result:** all tracked content says SurveyScraper5. Disk folder rename left to
  the user (steps in STATUS): close VS Code, rename the repo folder + the
  `.claude/projects` key folder, reopen; venv recreation next session.
- **Learned:** the TDX-folder bat copies on G: were still pointing at the
  **pre-migration** `cSurvey\dev\production\tools` — the 2026-08-16 migration
  updated the repo's canonical bats but nobody re-synced the deployed copies.
  Deployed-copy sync deserves a standing check whenever `production/tools/` changes.
- **Next:** ~~user performs the folder rename~~ → done same day: folder + Claude
  project-key folder renamed by user, venv recreated, 7/7 tests + `sb stats` +
  `sb inspect` green under `Programming\SurveyScraper5`. Rename closed.

### 2026-08-23 — OSZ v10 template finalised + osz-template workbench (agent) ✅

- **Did:** answered "what did I want changed in the next OSZ" from
  `crospeleo-automation/TODO` (§"OSZ template overhaul", §"replace sa with s"), then
  wrote Croatian placeholder texts for the 11 narrative fields
  ([osz-template/docs/placeholders.md](../stages/4O-osz/template-workbench/docs/placeholders.md)),
  grounded in `osz_parser.py` field specs, `RULES.md`, the CroSpeleo UI inventories
  and the three archived OSZ samples (502/795/811). Created
  `features/cave-dossier/osz-template/` (templates + archive, docs, tools, mockups)
  with three tools: `inspect_osz.py` (layout/index/controls dump), `check_conformance.py`
  (checkbox vocab diff vs CroSpeleo + `OSZParser._canonical_key` alias check + control
  hygiene), `make_mockup.py` (fills the template with SUE 811 data). Audited three
  template iterations across the session (v10.0 → v10.1 → final v10) and generated a
  filled mockup for each.
- **Result:** template finalised. Six checkbox groups now match CroSpeleo exactly —
  Podrijetlo imena (6), Stanje ulaza (10), Hidrološka (8), Hidrogeološka (10),
  **Perspektiva daljnjeg istraživanja (12/12)**, Vrsta objekta (8, forms confirmed
  against the live dropdown). Prirodne opasnosti 8 of 13 (anthropogenic labels split
  into their own group), Antropogene deliberately trimmed to `onečišćenje otpadom` +
  `minsko-eksplozivna sredstva`, snow/ice reduced to two presence checkboxes. Three
  defects found and fixed by the user: no `multiLine` on any narrative control (Enter
  was blocked), a signature-row cell squashed 1851→250 twips (date wrapped vertically,
  pushed the form to 5 pages), and `Povijesni podaci` printing at 11 pt. Final mockup
  is 4 pages, all 15 controls filled, 9 boxes ticked.
- **Learned:** (1) **python-docx cannot see content-control text at all** — verified on
  1.2.0: `paragraph.text`, `cell.text` and `document.paragraphs` all skip `w:sdt`, and a
  cell-level control hides its whole `w:tc` from `row.cells`. Every field the new
  template puts in a control reads as empty for today's parser; it must read
  `w:sdtContent//w:t` and treat `w:showingPlcHdr` as empty, else untouched placeholders
  get ingested as real text (measured: the Mikroklimatski placeholder alone would fire
  `led - stalno`, `snijeg - stalno`, 6,7 °C, 95 %, strujanje `povremeno`). (2) A
  plain-text control may not contain a second `w:p` — Word calls the file corrupted even
  with `multiLine="1"`; use `<w:br/>`. Duplicated `w14:paraId` breaks it the same way.
  (3) Ticking a checkbox needs `w14:checked val="1"` **and** the run's `w:sym` swapped to
  the checkedState char, else it looks empty. (4) CroSpeleo's Vrsta objekta vocabulary is
  asymmetric: `jama sa špiljskim ulazom` but `špilja s jamskim ulazom`. (5) `RULES.md` §2
  lists a stale Izvor-koordinata option set; `_COORD_SOURCE_OPTIONS` in the parser is
  authoritative.
- **Next:** teach the fetcher content controls (`w:sdt` + `w14:checkbox`), then the
  mapping rules in [audit-v10.2.md](../stages/4O-osz/template-workbench/docs/audit-v10.2.md) §"Pravila
  preslikavanja" — notably `onečišćenje otpadom` → also Opasnosti `otpad u objektu`,
  MES → two CroSpeleo controls, and the snow/ice presence rule that can retire
  `infer_snow_ice_negative`.

### 2026-08-22 — SB restructure designed: single master table + Za istražit as PQ view (agent) ✅

- **Did:** settled the SB queue question with the user. Confirmed via sandbox
  inspection that Istraženi/Nesređeni are already Power-Query views (`IO_v2_1`,
  `NO_v2_1`; DataMashup present), Svi objekti is table `SO_v2_1` (A2:Z1119), Za
  istražit is `Table_4` (A2:M191, has X/Y HTRS so dropping GK loses nothing, GK
  cells are literals not formulas). Wrote the Claude-in-Excel migration prompt
  (`docs/sb-restructure-excel-prompt.md`): merge Za istražit rows into Svi objekti
  **by year**, flag = `za istražit, <old Broj>, <note>` prefix in **Napomena**
  (user's call — overrode the dedicated-Status-column suggestion), renumber Redni
  broj wholesale, old sheet kept as ARHIVA rollback, new Za istražit = PQ view
  filtered on the Napomena prefix.
- **Result:** decision recorded; execution is the user's (in Excel). Column-name
  drift flagged: user's "Godina ili datum istraživanja"/"Autor nacrta" mapped to
  the real "Godina ili period istraživanja"/"Autori nacrta".
- **Learned:** the single-master + PQ-view pattern was already the workbook's own
  idiom — Za istražit was the only hand-maintained lifecycle table; the flag-in-
  Napomena format doubles as traceability (old Broj embedded). Filename bump would
  break two tool configs (ours + crospeleo's .env) — warned in the prompt doc.
- **Next:** user runs the prompt in Excel → refresh sandbox copy → M2 dossier
  skeleton with a `sb za-istrazit` queue reader on the Napomena prefix.

### 2026-08-16 — M0 docs scaffold + M1 SB read-only communication (agent) ✅

- **Did:** superapp docs layer (root `ARCHITECTURE.md` with the canonical 1/2.1a-c/2.2
  numbering, `STATUS.md`, `shared/glossary.md`, `/wrap-up` skill that commits);
  scaffolded this feature (pyproject src-layout, `cavedossier` CLI, slim
  config.yaml+.env instead of crospeleo's profile system); ported
  `normalization.py` (verbatim), `sb_safe_io.py` (near-verbatim, write path dormant),
  `sb_loader.py` → trimmed `SBReader` (kept header autodetect / canonicalization /
  `__excel_row_number`, stripped queue machinery, added `find_caves` with substring
  fallback). 7 unit tests on a synthetic mini workbook. Sandbox copy of the live SB
  taken to `example/sb-sandbox/`; all three commands (`sb columns/inspect/stats`)
  verified on it; one read-only LIVE run — stats identical to sandbox.
- **Result:** SB communication established, read-only, 1117 rows / 26 columns.
  Inspect of Konglomeratača (SUE 570, Excel row 722) returns the full row correctly.
  Honest limit: user hasn't eyeballed rows against Excel yet, and one introduced
  off-by-one (`__excel_row_number`) was caught only because the port was reviewed
  against the original — trust the ported originals.
- **Learned:** the workbook has a **"Za istražit"** sheet — likely the
  caves-to-be-explored queue from the app vision, no custom filter needed; the
  dimension columns for M6 write-back are **`Duljina`/`Dubina`** (plain meters);
  crospeleo's `EXCEL_WORKBOOK_SAFETY.md` is itself a port from a portfolio-tracker
  project (references `chp_portfolio_master_v1.2.xlsx`) — the principles are generic.
- **Next:** user eyeballs 2–3 known caves via `sb inspect`; confirm "Za istražit"
  semantics; then M2 (dossier skeleton: model + intake + statement gating + `report`).
