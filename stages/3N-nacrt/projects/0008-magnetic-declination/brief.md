# Task brief: magnetic declination correction (Nm → Ng) for a survey

- **ID:** 0008-magnetic-declination
- **Status:** `validation` – T1 accepted by the user 2026-12-01 (overlay right; GUI F9 + save kept
  the attributes); T2–T9 built the same day ([§9](#9-build-record-2026-12-01)). Open: the first real
  cave ticked on the dashboard and run to 3c on the Drive (the user's opt-in), then `/publish`
- **Owner:** both
- **Opened:** 2026-11-29 · **Closed:** —
- **Read first:** [CLAUDE.md](../../../../CLAUDE.md), [3N README](../../README.md),
  [calculation-engine.md](../../reference/calculation-engine.md) (§Geographic anchoring, warping),
  [0004 brief](../0004-nacrt-finishing/brief.md) (the north arrow), the original app's
  `../SurveyScraper/SurveyScraper/surveyscraper/services/magdec.py` (NOAA client, read-only reference)

> Self-contained: a fresh session can pick this up cold.

## Contents

1. [Problem](#1-problem)
2. [Context — verified facts](#2-context--verified-facts)
3. [Decisions (2026-11-29)](#3-decisions-2026-11-29)
4. [Design](#4-design)
5. [Consequences](#5-consequences)
6. [Risks and what T1 must prove](#6-risks-and-what-t1-must-prove)
   - [6a. T1 results (2026-12-01)](#6a-t1-results-2026-12-01)
7. [Tasks T1…T9](#7-tasks-t1t9)
8. [Definition of done](#8-definition-of-done)
9. [Build record (2026-12-01)](#9-build-record-2026-12-01)

---

## 1. Problem

Every nacrt the pipeline produces is drawn in **magnetic north**: TopoDroid never sets a declination
and cSurvey is told not to correct. Yet the KORAK 3a north arrow is labelled a plain `N` (0004
choice), which reads as geographic. The operator should be able to tick one box per cave (SB or Gost)
and get the survey rotated to **geographic north**, with the declination computed automatically from
the survey date and the entrance coordinates, and the arrow should then say `Ng`. Unticked, it should
honestly say `Nm <year>`.

## 2. Context — verified facts

- **cSurvey already does the correction natively.** With `<properties nordcorrectionmode="1">`
  (`NordCorrectionModeEnum.DeclinationBySession`, cSurvey/cSurveyPC/cSurvey.vb:120-123) and per
  `<session nordtype="0" declinationenabled="1" declination="X">` (read at cSession.vb:444-446,
  written :530-532), the Therion input gets `declination X deg` per session group
  (modExport.vb:3191-3197, 3449-3462). With `nordcorrectionmode="0"` it forces `declination 0.00 deg`.
  Raw azimuths are never touched.
- **TopoDroid's declination is lost today.** TopoDroid writes `manualdeclination=…` (TDExporter.java
  :407-418, see [zip-and-csx-format](../../reference/topodroid/topodroid-zip-and-csx-format.md) l.116), an
  attribute cSurvey does not read, and always `nordcorrectionmode="0"`. Corpus check 2026-11-29:
  **55/55 real `.csx` files** have one session, `manualdeclination="0"`, `nordcorrectionmode="0"`,
  and a session `date` present (`YYYY.MM.DD`; cSurvey-saved files use ISO `2025-06-18T00:00:00…`).
- **The sketch is bound and warps.** FixTopoDroid forces `BindSegments()` on every imported item
  (modImport.vb:368, 377); after a recalc bound points are morphed by an affine matrix from old-vs-new
  shot geometry (cDesignPlan.vb:207-261, cCalculate.Plot.cData.vb:58-89). Files carry
  `designwarpingmode="1"`.
- **The headless recalc saves but does NOT warp today** (corrected by T1, §6a finding 0):
  `csurvey_driver.py recalc <in> -o <out>` → `csurvey_headless.ps1` invokes
  `cCalculate.Calculate(PerformWarping:=True)` then `SaveTo` (csurvey_headless.ps1:204-223), but the
  unhandled warping-details event cancels the warp. T4 fixes it.
- **North-arrow label** (cItemCompass.vb:340-373, attrs :476-490): Manual mode `m="1"` + `n`
  Geographic → `N`; Magnetic → `Nm <ny|today>`. `hnv="1"` (HideNorthValue) suppresses that value
  and prints only `text` (after `ReplaceGlobalTags`), centred above the arrow. The `compass3.svg`
  clipart contains no text. So `m="1" hnv="1" text="Ng"` prints exactly `Ng`.
- **GPS route is not wanted**: with `<gps enabled="1">` Therion computes its own declination *and*
  rotates to grid north by meridian convergence (cDesign.vb:1001). All real files have `enabled="0"`.
- **Offline model**: `pygeomag` 1.1.0 (PyPI, pure Python, no deps) bundles WMM 2010/2015/2020/2025
  coefficients → dates 2010-01-01…2029-12-31. No network, no API key (the old app's NOAA call needed both).

## 3. Decisions (2026-11-29)

User's answers (to be copied to `docs/design-decisions.md` at close-out):

| # | Decision | Why |
|---|---|---|
| D1 | The label **replaces** the `N` in cSurvey's own text slot above the arrow | pure attribute change, layout height unchanged |
| D2 | Magnetic reads **`Nm <year>`** (survey year), geographic reads **`Ng`** (user 2026-12-01: `Nm`/`Ng`, not `mN`/`gN`; matches cSurvey's own `Nm`) | magnetic north drifts ~0.1°/yr; geographic does not. Supersedes 0004's plain `N` |
| D3 | **Off by default, opt-in per cave** (SB and Gost alike) | nothing changes for a cave unless the operator ticks it |
| D4 | Date = the session date, **prefilled and editable**; the step **blocks only** when it is missing, unparseable, in the future or before 2010 | 55/55 exports carry it; a gate on every cave would be noise |

Technical calls made in this design (confirm or overturn at review):

| # | Call | Why |
|---|---|---|
| C1 | Use cSurvey's native session declination, **never rewrite azimuths** | reversible, raw data kept, cSurvey/Therion stay authoritative |
| C2 | Apply **after import** (last step of KORAK 2) and **recalc headlessly** at once, not in KORAK 1 | at KORAK 1 the sketch is still unbound, unrotated TopoDroid geometry. Rotating the centerline before binding would misbind the sketch (~8.7 m off per 100 m from the origin at 5°). After binding, warping carries it |
| C3 | Offline `pygeomag` WMM is the only production source. The NOAA client from `magdec.py` is a **dev-only cross-check** | fail-soft + `--offline` rule, no key, fastest |
| C4 | Coordinates: SB X/Y (HTRS96/TM, EPSG:3765) → WGS84 via `pyproj`; Gost → the typed X/Y; else a default point (centre of Croatia) | across Croatia the declination varies by roughly a degree. T8 measures the real spread so the default's worst error is known |
| C5 | A per-cave setting file `deklinacija-objekt.json` in the `SB_<broj>_…` leaf (Gost: the project folder), found like `tdx-mapping-objekt.json` (tdx_mapping.py:35, 58) | travels with the survey on the Drive; separate from the mapping, so "reset mapping" does not wipe it |
| C6 | Staleness is checked **against the file's own state**, not mtimes: the dashboard compares the setting with the newest file's `nordcorrectionmode`/`declination` | self-healing; Drive mtimes are unreliable |
| C7 | Value rounded to **0.01°** (Therion's `0.00` format); a declination is computed **per session** from that session's date | multi-session files get the right value each |

## 4. Design

### 4.1 The tool — `production/tools/declination.py` (standalone, like every 3N tool)

```text
python $T\declination.py show  <file | INTAKE --sb N> [--json]          # inputs, computed value, file state
python $T\declination.py apply <file | INTAKE --sb N> [--date YYYY-MM-DD] [--value DEG]
                               [--htrs X Y | --latlon LAT LON] [--no-recalc]
python $T\declination.py off   <file | INTAKE --sb N> [--no-recalc]     # back to magnetic (mode 0)
```

- **Compute**: `pygeomag` WMM for (lat, lon, the decimal year of the session date, altitude 0).
  `--value` overrides it (a manual or legacy value). Missing `pygeomag` → a note, and `apply`
  works only with `--value`.
- **Apply** (in place: the `_postp` is the operator's working file and Drive keeps versions):
  `<properties nordcorrectionmode="1">`, every `<session>` gets `nordtype="0" declinationenabled="1"
  declination="X.XX"`, a stale `manualdeclination` is dropped, then `csurvey_driver.recalc(f, f)`.
  `off` sets mode 0 and `declinationenabled="0"`, then recalcs.
- **Refuses** (with a note, file untouched): `<gps enabled="1">`, a session without a usable date
  and no `--date`, or a date outside the model (2010–2029).
- **Recalc fails** (cSurvey missing) → the attributes are still written; message: open it in
  cSurvey and press F9 (Izračunaj) before correcting the sketch. 4.3 then catches the stale geometry.
- Reads `deklinacija-objekt.json` when no flags are given:
  `{"enabled": true, "date": "2025-06-18", "coords": {"src": "SB", "x": …, "y": …}, "value": 4.87, "model": "WMM2025", "computed": "2026-11-29"}`.
  Parsed tolerantly (Excel/Word mangling, missing keys → defaults + a note).

### 4.2 KORAK 2 hook

`fix_imported_linetypes.py` ends (after the theme step) with `declination.apply_step(path)` when
the cave's setting is enabled. `--no-declination` skips it. KORAK 2 output is therefore already rotated
and recalculated when the operator opens it to correct the sketch.

**Toggled later** (after KORAK 2): the dashboard offers "Primijeni na _postp" → `declination.py
apply|off` on the `_postp`, then marks 3a–3c stale. 3a must re-run because the rotated plan bbox changes
the layout. KORAK 4 does not need re-running (4.4).

### 4.3 KORAK 3a — the arrow label + a stale-geometry guard

`nacrt_finish.add_compass` keeps `m="1"` and adds `hnv="1"` plus `text`:
- mode 1 → `Ng`
- mode 0 → `Nm <year>` (one session year; several → `Nm 2024–2025`, en dash)

An existing compass (type 15) gets its label **updated** instead of the current "already has one,
skip". **Guard**: if mode 1, 3a compares one long shot's cached plan direction with azimuth +
declination. If they disagree by more than 0.5°, the file was never recalculated, so 3a refuses
with "otvori u cSurveyu i pritisni F9" (T1 confirms that the cached `<data>` makes this check
possible).

### 4.4 Dashboard

- **3N › Deklinacija** — a new sub-page under 3N beside "Mapiranje simbola" (app.js:402 lists the
  kids; new `static/declination.js` + a `gui/declination.py` API). It shows:
  - the tick box "Ispravi magnetsku deklinaciju – nacrt u geografskom sjeveru (Ng)"
  - the date, prefilled from the newest file's session date (editable; red and blocking per D4)
  - the coordinate source (SB X/Y, or the default point)
  - the computed value live (`show --json`)
  - the state of each existing file (raw / `_prep` / `_postp` / `_postp_resolved`: Nm or Ng)
  - "Primijeni na _postp" when the newest file disagrees with the setting

  Saving writes `deklinacija-objekt.json`.
- **workflow.py**: when the setting ≠ the `_postp`/`_postp_resolved` state (C6), steps 3a/3b/3c are
  `stale` with "deklinacija promijenjena – ponovi KORAK 3a".
- **Gost page**: the same panel inside the Gost project (`gui/gost.py`). Coordinates come from the
  typed HTRS96 X/Y (gost.py:367 already validates them) and the setting file lives in the project folder.

### 4.5 Shared defaults

A `declination` block in `production/tdx-mapping.json` — the 3N kit's shared settings, managed by
`/csurvey-defaults`. It holds `enabled_by_default: false` (D3), `default_point` (lat, lon of the centre
of Croatia) and `round: 2`.

## 5. Consequences

| Area | Effect |
|---|---|
| Raw data | Untouched; `off` restores magnetic north exactly |
| Plan sketch | Rotates with the centerline by warping (C2). **T1 must prove it**, including the orientation of rotatable signs (warping moves points; whether a sign's `orientation` angle also turns is unverified) |
| Profile | Extended elevation is azimuth-independent, so no visible change |
| 3a layout | Computed on the rotated plan; may pick a different layout, so the menu re-runs |
| 3b dimenzije / OSZ | Lengths, depth and vertical range are rotation-invariant. Entrance width/height (entrance_dims.py) **to be checked in T1** before/after. No OSZ or SB change |
| North arrow | Every nacrt from now on reads `Nm <year>` or `Ng`. **Already delivered nacrti keep `N`** until re-run (backlog) |
| Gost | Same capability; coordinates typed by the operator |
| Illustrator route (4S) | Not touched; that route has no cSurvey arrow (backlog) |
| GPS-enabled surveys | Refused with a note (Therion would apply its own declination + grid convergence) |
| Prod bundle | `pygeomag` added to the dependencies and to `build_prod.py`'s bundle; ships via `/publish` |
| Offline | Fully offline; NOAA only in a dev script |

## 6. Risks and what T1 must prove

1. The sketch, cross-sections and text labels land on the rotated centerline after one headless recalc.
2. Rotatable signs (slope arrows, water flow) keep the right absolute orientation, or the drift is
   measured and the fix specified.
3. A cSurvey GUI open + save of a mode-1 file keeps the attributes (no silent reset).
4. Dimensions and entrance size before vs after are equal within rounding.
5. The cached plan geometry is readable enough for the 4.3 guard.

### 6a. T1 results (2026-12-01)

Cave SB 1465 Lidar_158 (107 shots, sketch bound by KORAK 2), declination 5.00. Full log, files and
figures: `runs/2026-11-29-spike/RUNLOG.md` (gitignored; the essentials are here).

**Finding 0 – today's headless recalc never warps (a production bug, independent of 0008).**
The centerline rotated 5.011° but no sketch point moved. `cPlotPlan.Calculate` raises
`OnWarpingDetails` when `Properties.ShowWarpingDetails` is True (the default,
cSurvey/cSurveyPC/cProperties.vb:793, 1096); headless there is no handler, so the event's `Result`
stays `DialogResult.None` and neither branch warps (cPlotPlan.vb:1152-1157; profile
cPlotProfile.vb:864). The unprocessed shots keep `c="1"` on `planpd`. **Fix, proved on a spike copy
of the .ps1:** in `recalc`, save `ShowWarpingDetails`, set it `$false` before `Calculate`, restore it
before `SaveTo`. This also matters today: 3c's recalc never carried the sketch after a shot edit.

| # | Answer |
|---|---|
| 1 | **Yes, with the .ps1 fix.** Centerline 5.011°, sketch (1062 points, every item type) 5.012°, max residual 0.013 m (the 0.01 m point rounding). Profile unchanged (≤ 0.01 m). A second recalc moves nothing; `off` + recalc returns to Nm within 0.01 m. No cross-sections in this cave; they warp through the same loop (cPlotPlan.vb:1177-1199). |
| 2 | **No – signs drift by −D; fix specified.** Warping moves a sign's point, not its `angle` (30.00 stays 30.00). `cItemSign` draws with `Matrix.RotateAt(angle)` (cItemSign.vb:326), clockwise in the same frame the warp rotates. So `apply` adds D to `angle` of plan type-6 items in Rotable mode (writes it even when it was 0); `off` subtracts it. No real `_postp` has an angled plan sign today. Texts are `textrotatemode="1"` (Fixed) and correctly stay horizontal. |
| 3 | **Statically yes; GUI check pending (user).** `nordcorrectionmode` and the session `nordtype/declinationenabled/declination` are always written (cProperties.vb:1195, cSession.vb:530-532); the headless save kept them. |
| 4 | **Yes.** `dimensions` identical; 3a entrance `17.77 × 1.54 m` and `jama 3.99 × 7.81 m` in both; height/depth +0.00/−30.86 both. Same layout (1:200 side by side); plan bbox 6.34 × 19.49 → 6.70 × 19.40 m. |
| 5 | **Yes, but the guard needs two checks.** (a) shot `<data b>` vs `bearing + D` > 0.5° → never recalculated (spike: 5.10°; healthy files ≤ 0.10°, loop closure). (b) a *bound* shot (its id in the plan's `S<id>` point bindings) whose `planpd` has `c="1"` → recalculated without warping. Check (a) alone passes such a file. |

## 7. Tasks T1…T9

Ordered. T1 is high-judgement and gates the rest. T2–T7 are mechanical and can run in separate
sessions. Fixture pair for all: one real 2025 cave's `_postp.csx` (copy it into
`runs/2026-11-29-spike/`, which is gitignored) plus a synthetic two-session mini `.csx` under `production/tools/tests/fixtures/`.

**T1 — Spike (one real cave, no code in production).** Input: a real `_postp.csx`. Hand-edit the
attributes from §2 with declination 5.00, run `csurvey_driver.py recalc` into a copy, then
`csurvey_driver.py dimensions` on both. Open both in cSurvey and screenshot the plan. Output:
`runs/<date>-spike/RUNLOG.md` answering §6 points 1–5. Accept: the user confirms the overlay looks
right. Any NO stops the build and comes back here.

**T2 — Compute core.** `declination.py`: `compute(lat, lon, date) -> (value, model)` with pygeomag,
`htrs_to_wgs84(x, y)` (pyproj EPSG:3765→4326), `parse_session_date()` (both formats), the D4 date
checks. Tests: three reference values (dev script queries NOAA once and hard-codes the results,
tolerance 0.1°), both date formats, the bounds. Accept: `pytest` green.

**T3 — XML apply/off/show + the setting file.** `apply`/`off`/`show [--json]` on `.csx` and
`.csz`, `--no-recalc`, the refusals of §4.1, tolerant `deklinacija-objekt.json` read/write with an
upward search like tdx_mapping.py:58. Tests on the synthetic fixture: attributes exact,
idempotent, `off` round-trips. `apply`/`off` also turn plan sign angles ±D (§6a.2), tested both
ways. Accept: green + `show` on the real fixture prints sensible values.

**T4 — KORAK 2 hook + recalc.** First the warping fix in `csurvey_headless.ps1` `recalc` (§6a
finding 0), with a test that a shot edit now carries the sketch. Then `apply_step` called last in
`fix_imported_linetypes.py`;
`--no-declination`; fail-soft when the recalc fails. Accept: KORAK 2 on the real fixture with the
setting on yields a recalculated Ng `_postp`; with it off it is byte-identical to today's output.

**T5 — 3a label + guard.** `add_compass`: `hnv="1"` + `text` per §4.3, updating an existing compass,
the multi-year en-dash label, the stale-geometry guard with both checks of §6a.5. Tests: mode 0
one/two years, mode 1, the existing compass, an un-recalculated mode-1 file refused, a
recalculated-but-unwarped one refused. Accept: printed PDF (3b) shows
`Nm 2025` / `Ng` in place of `N`.

**T6 — Dashboard 3N › Deklinacija.** API (`gui/declination.py`: get/save/show/apply), the
sub-page, the workflow staleness (C6), help text (help.js). Croatian strings use the en dash.
Accept: on a real cave, tick → save → KORAK 2 → the sub-page shows Ng on `_postp`; untick →
"Primijeni" → Nm; 3a–3c go stale and clear after a re-run.

**T7 — Gost panel.** The same panel on the Gost page, the setting file in the project folder,
the coordinates from the typed X/Y. Accept: one Gost project end-to-end to `gost nacrt` with Ng.

**T8 — Live validation sweep (terminal first).** `declination.py show --json` over every SB cave
with coordinates and an intake `.csx`. Compare to NOAA (dev script, key in `.env` `NOAA_API_KEY`,
throttled) and report the max |Δ|. Also report the spread of values across Croatia, i.e. the default
point's worst error. Then one cave end-to-end through 3c, checked at its Drive destination.
Reference caves 651/764/1320 if they have intake `.csx`.

**T9 — Docs close-out + packaging.** The feature-dev Phase 4 checklist:
- 3N README (KORAK 2 flag, the new tool, the sub-page) and `docs/commands.md`
- `production/README.md` + `tools/README.md` rows, `tdx-processing-protocol.md` step
- `docs/design-decisions.md` (D1–D4, C1–C7 with what T1/T8 validated) and ARCHITECTURE/STATUS rows
- `pipeline.yaml` if the gui module needs claiming; `pyproject` dependency `pygeomag`, and the bundle
- PORTING.md row if any of `magdec.py` is copied into the dev script
- the backlog lines below; then `python tools/pipeline_doctor.py`

## 8. Definition of done

- A ticked cave's nacrt is rotated to geographic north, reads `Ng`, and its dimensions are unchanged.
- An unticked cave reads `Nm <year>`. Toggling either way self-heals through the dashboard's stale steps.
- Gost has the same option.
- Works offline and degrades with a note when cSurvey or `pygeomag` is missing.
- Suite green, doctor clean.

### Backlog (dated 2026-11-29, add to journal/backlog.md at close-out)

- Optionally relabel already delivered nacrti (`N` → `Nm <year>`) on their next re-run, or by a batch.
- 4S Illustrator route: put the declination and the north type into the sastavnica, or a note.
- `inspect_survey.py`: report session date, declination and nordcorrectionmode.
- WMM2030 lands in Dec 2029: bump pygeomag, extend the D4 upper bound.

## 9. Build record (2026-12-01)

| Task | Done | Where |
|---|---|---|
| T1 | accepted; risk 3 confirmed by the user's GUI save (`gn_warp.csx` 20:11, mode 1 + 5.00 kept) | §6a, `runs/2026-11-29-spike/RUNLOG.md` |
| T2 | `compute` (WMM2010/2015v2/2020/2025 by date), own HTRS96/TM inverse (< 1 mm vs pyproj), `parse_date` (TopoDroid, cSurvey, `18.6.2025.`), D4 bounds; NOAA: 3 points ≤ 0.054° (IGRF before 2025, NOAA serves only the current WMM) | `production/tools/declination.py`, `noaa_check.py` |
| T3 | `show [--json]` / `apply` / `off` on `.csx`/`.csz`, refusals, sign angles ±D (C8), tolerant `deklinacija-objekt.json` | `declination.py`, `tests/test_declination.py` |
| T4 | the `.ps1` warping fix (§6a finding 0); `apply_step` last in KORAK 2, `--no-declination`, fail-soft (F9 note) | `csurvey_headless.ps1`, `fix_imported_linetypes.py` |
| T5 | `Nm <year>` / `Nm 2024–2025` / `Ng` via `hnv="1"` + `text`; an existing arrow relabelled; the two-check guard (C9) | `nacrt_finish.py`, printed PDFs checked |
| T6 | 3N › Deklinacija page (tick, date, manual value, coords, computed values, every file's north, Primijeni / Vrati), actions `3n-dekl-apply/off/show`, workflow staleness (C6), help | `gui/declination.py`, `static/declination.js`, `workflow.py`, `catalog.py`; SB X/Y joined `sb_index` |
| T7 | the same panel on /gost (KORAK 2 › Deklinacija…), coords = typed X Y, hidden steps `dekl-apply/off` | `gui/gost.py`, `static/gost.js` |
| T8 | 9 live intake caves: all correctable, NOAA Δ ≤ 0.005°; spread over 1,475 SB coordinates 4.44–5.15° (2025-06-01), default point worst error 0.47°. Local end-to-end on SB 1465 (KORAK 2 → 3a → 3b): `Ng`, lengths/depth unchanged. Reference caves 651/764/1320 have no intake survey | `sweep.py` |
| T9 | READMEs, commands, decision record, STATUS, backlog; `pygeomag` = pip extra `[nacrt]`, in the bootstrap; `declination.py` in the bundle's tool list | — |

Not done on purpose: a real cave on the Drive ticked and run to 3c. That is the operator's opt-in (D3)
and changes their working file, so it waits for the user.
