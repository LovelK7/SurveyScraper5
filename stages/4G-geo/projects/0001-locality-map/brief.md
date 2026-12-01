# Task brief: 4G locality map – entrance, RGI toponyms and DMV hillshade on a web map

- **ID:** 0001-locality-map
- **Status:** `validation` (plan 2026-12-01; D1–D9 settled the same day; **T1–T9 and T11 a/c/d built
  the same day**; T11 b after the user's OK, same evening; the user tried the map and saved a choice on
  SB 357. Open: `/publish`, and the backlog items)
- **Owner:** both
- **Opened:** 2026-12-01 · **Closed:** —
- **Read first:** [CLAUDE.md](../../../../CLAUDE.md), [4G README](../../README.md),
  [locality.py](../../src/cave_dossier/geo/locality.py), [rgi_client.py](../../src/cave_dossier/geo/rgi_client.py),
  [elevation.py](../../src/cave_dossier/geo/elevation.py), [provision.py](../../src/cave_dossier/geo/provision.py),
  [4O prefill.py](../../../4O-osz/src/cave_dossier/osz/prefill.py) (`_resolve_fields`, `merge_locality`),
  the dashboard [app.js](../../../0P-platform/src/cave_dossier/gui/static/app.js) (`TOP_GROUPS`, `topPanel`)
  and [server.py](../../../0P-platform/src/cave_dossier/gui/server.py) (`csurvey_status`),
  [design-decisions.md](../../../../docs/design-decisions.md) §"Dashboard" (stdlib server, plain JS, no build step)

> Self-contained: a fresh session can pick this up cold.

## Contents

1. [Problem](#1-problem)
2. [Context – verified facts](#2-context--verified-facts)
3. [Static vs dynamic – measured](#3-static-vs-dynamic--measured)
4. [Decisions](#4-decisions)
5. [Design](#5-design) – [5.5 scale tiers and regional names](#55-scale-tiers-and-regional-names)
6. [Risks](#6-risks)
7. [Tasks T1…T11](#7-tasks-t1t11)
8. [Definition of done](#8-definition-of-done)

---

## 1. Problem

The 4G finders decide Županija, Grad/općina, Najbliže mjesto and **Lokalitet** for every OSZ. Today
they do it blind. `geo locate` prints text, the Lokalitet heuristic (the closest *topographic* RGI
name within 1.5 km) cannot be seen or overruled, and the dashboard's 4G tab is three plain buttons.
The operator needs to:

- **see** the entrance on a base map, with the terrain shown by hillshading from the offline DMV;
- see the **closest RGI toponyms**, how far each one is and in which direction, and **which ones went
  into Lokalitet**;
- **untick** a chosen toponym or **tick** others, so that their choice becomes the cave's Lokalitet;
- see at a glance whether the one-time geo data is on this computer: **"JEDNOKRATNO – Preuzmi geo
  podatke"** as a folded first row with status icons, like 3N's cSurvey setup panel
  (commit 0aacab5).

## 2. Context – verified facts

**Finders** (all fail-soft, all with `--offline`):
- `LocalityFinder.locate()` (locality.py:118) runs the DGU admin point-in-polygon, then
  `RGIClient.query_nearby()`: live WFS `wfshr:nippimenovanomjesto` with `DWITHIN` and radius
  `geo.rgi_radius_m` = 2000. It falls back to the offline `rgi_named_places.gpkg` (125,731 points,
  EPSG:3765).
- **`NamedPlaceHit` carries no coordinates** (models.py:15): `identifikator`, `geografskoime`,
  `vrstaobiljezja` and `distance_m` only. Both query paths *have* the point (WFS
  `geometry.coordinates` at rgi_client.py:115; gpkg `row.geometry`) and throw it away. The map needs it.
- Lokalitet rule (locality.py:218-247): SB value wins. If SB is empty, the first distance-sorted hit
  that passes `is_topographic_locality_feature()` and lies within `_LOCALITY_APPEND_RADIUS_M` = 1500 m
  is used. Excluded types: roads, settlements and hamlets (zaseoci), chapels and churches,
  monuments… (`_NON_LOCALITY_VRSTA_KEYWORDS`).
- Najbliže mjesto: **geo-admin wins** (user 2026-09-01). It is the DGU naselje that contains the point.
- **RGI is points only, with no extent** (checked 2026-12-01).
  - The WFS has exactly one feature type, `wfshr:nippimenovanomjesto`. Its schema is `identifikator`,
    `vrstaobiljezja`, `geografskoime`, `jezik`, `status` and `geom: gml:PointPropertyType`. The local
    gpkg has 125,731 Point rows.
  - There is no polygon, no extent and no parent/hierarchy field. A regional feature is **one
    label-anchor point**: Velebit `planina` ×1, Ćićarija ×1, Biokovo ×1, Gorski kotar `područje` ×1,
    Ličko polje `polje u kršu` ×1. Other rows with the same name are different features (a hotel, a
    beach…).
  - So a cave on Velebit can be tens of km from "Velebit". **Distance ranks small features well and
    regional ones not at all.**
  - What *does* carry scale is `vrstaobiljezja`: 269 values that sort cleanly from
    `ponikva, vrtača, do, dolac` and `vrh` (302 / 8,173) through `dio planine` (3,531) and `brdo` up to
    `planina` (33), `gora` (25), `planinski lanac` (1), `polje u kršu` (55), `otok` (82),
    `područje` (48) and `park prirode` (13).
- 4O consumes the finding at prefill.py:124-135 and :338-347 (a `geo-rgi` Lokalitet also lands in
  `dopune-sb.csv`). `merge_locality()` (prefill.py:808) **re-adds old-OSZ tokens** on top of SB's.

**DMV** (`data/geo/dem/RH_ELEV_<n>.tif`, fetched lazily per cave by `geo kota`):
- EPSG:3045 (ETRS89/TM33), **20 m cells** (19.98 m; elevation.py calls it the "25 m-class"
  grid), 2073 × 2073 cells ≈ 41 km square, float64, uncompressed, nodata −9999. This machine has 6 tiles.
- Tiles overlap at seams, and a nodata hole in one tile can hold valid terrain in its neighbour
  (elevation.py:96-100), so a hillshade window has to mosaic every covering tile.

**Base maps** (probed 2026-12-01 with a neutral bbox over Zagreb):
- DGU TK WMS `https://geoportal.dgu.hr/services/tk/ows`, layers `TK25`, `TK25_NOVI`, `TK100`,
  `TK200`. A `GetMap` in **EPSG:3857** works: a 256 px PNG in 0.42 s.
- DGU DOF WMS `https://geoportal.dgu.hr/services/inspire/orthophoto_2021_2022/ows`, layer
  `OI.OrthoimageCoverage`. Its capabilities list only 3765/4326/4258/3035, but a GetMap in
  **EPSG:3857** works anyway: a 256 px JPEG in 0.25 s.
- So Leaflet's stock `L.tileLayer.wms` works against both. No Proj4Leaflet and no custom CRS are needed.

**Dashboard constraints** (design-decisions §Dashboard, 2026-09-24):
- The server is **stdlib only** and runs in the base install. The front end is **plain JS, no
  build step**. Static files ship via `[tool.setuptools.package-data] "cave_dossier.gui" = ["static/*"]`.
- Heavy work runs as **CLI jobs** (subprocesses streamed to the console). The 3N status panel calls a
  script and caches the JSON for `CSURVEY_STATUS_TTL` (server.py:231).
- Per-cave settings live as `*-objekt.json` in the cave's `SB_` leaf on the Drive
  (`tdx-mapping-objekt.json`, 0008's `deklinacija-objekt.json`).
- The one-time action is `geo-fetch`, group `"Jednokratno"` (catalog.py:272). No other stage uses
  that group name.

## 3. Static vs dynamic – measured

Timings on this machine, 2026-12-01 (script:
`C:\Users\LOVEL~1.IZR\AppData\Local\Temp\claude\61f11312d9a30afd\55f3c417-164c-43f0-88c8-56739dc7e441\scratchpad\bench.py`):

| Piece | Cost | Static | Dynamic |
|---|---|---|---|
| Finder, cold process (import geopandas 1.44 s + RGI gpkg 1.75 s + admin 1.03 s) | **≈ 4.2 s** | same | same |
| DMV hillshade, 6 km cave window (read + shade) | 0.011 s | same | same |
| DMV hillshade, full 41 km tile + reproject to 3857 | 0.50 + 0.24 s | – | – |
| Base map | 1 GetMap ≈ 0.3–0.4 s, server-side | ✓ (one mosaic, ~1 s) | browser, 256 px tiles in parallel, browser-cached |
| Renderer | matplotlib import **2.12 s** + render 800 px with 30 labels 0.67 s | ✓ | Leaflet ≈ 40 KB gz, parsed locally |
| Tick or untick a toponym | – | **re-render ≈ 0.7–3 s** (or SVG labels drawn by the client, which makes it half-dynamic anyway) | instant, client-side |
| Pan, zoom, change base layer | – | not possible | free |

**Verdict: static is not faster.** Both pay the same finder cost, and that cost is cached in both.
On top of it, static adds ≈ 3 s of matplotlib and a server-side base map, and it must re-render on every
tick. The spec's main interaction is ticking toponyms, which is exactly what a static image does
badly. **Build the dynamic map**: Leaflet 1.9.4 vendored into `static/`, so it works offline and
needs no CDN, with zoom, pan, a layer switcher and a scale bar.

The hillshade stays **preprocessed server-side** (Python, from the offline DMV) into a transparent PNG
that is embedded as an image overlay. The browser never computes relief.

## 4. Decisions

Settled by the user on 2026-12-01 (copy them to `docs/design-decisions.md` at close-out):

| # | Decision | Why |
|---|---|---|
| D1 | **operator's map choice > SB > RGI auto** for Lokalitet. If the choice differs from SB, the change is proposed in `dopune-sb.csv` (`ispravak – SB kaže …`). SB is never written | A deliberate choice made with the map as evidence is newer and better informed than a hand-entered SB cell. The same reasoning made geo-admin win Najbliže mjesto (2026-09-01) |
| D2 | The choice is kept in `lokalitet-objekt.json` in the cave's `SB_` leaf | It travels with the cave on the Drive, like `tdx-mapping-objekt.json`. If the file is deleted, the cave falls back to auto |
| D3 | Several toponyms are written **from small to regional**, joined with `", "`. Within one scale tier they are ordered by distance (§5.5) | The user's case: ten small names on a mountain plus the mountain itself, which distance alone would never pick because RGI has no extents |
| D4 | Najbliže mjesto is **not** pickable on the map. It is shown as context only (naselje outline and label) | geo-admin wins that field outright (2026-09-01) |
| D5 | Base layer: **DGU TK25** only, plus *Bez podloge* as the offline fallback. No DOF, no OSM | The user's choice. DGU already receives the entrance via RGI WFS and georef.hr, so no new third party learns cave locations |
| D6 | Ticking an *unsuitable* hit (naselje, chapel, road) is allowed, with a warning line | The operator decides. The heuristic only suggests |
| D7 | "Preuzmi geo podatke" also fetches the DMV tiles for **every SB cave with coordinates** (`--no-dem` to skip) | The map's hillshade and `kota` then work offline on a new machine. Measured 2026-12-01: **19 tiles, ≈ 650 MB** for 1,475 caves, fetched in 22 s |

| D8 | The *automatic* Lokalitet (no SB value, no operator choice) appends a regional name **only when it is backed by an extent**: the island the cave is on, or a protected area containing it (§5.5 a, b). Point-only regional names are offered on the map but never auto-picked | A single label point cannot say whether the cave is on that mountain; an extent can. T9 counts the caves whose prefill changes, and the user sees that list before it ships |
| D9 | SB's neighbouring caves are a regional source: a map suggestion with its count ("Velebit – 8/11 susjednih objekata"), **never auto-picked** | The society's own Lokalitet entries fill the gaps that the protected-area polygons leave (Ćićarija, the Kapelas, Svilaja) |

## 5. Design

### 5.1 Data: `cavedossier geo map <broj> [--offline] [--json]`

This is a new debug/feeder command in the `locate`/`kota` pattern. The terminal comes first, so its
output is proven before any UI uses it. It writes the cached `runs/geo/SB_<broj:04d>/map.json` and
`hillshade.png` (gitignored) and prints a short summary.

```jsonc
{
  "version": 1,
  "inputs": {"x": 345678.1, "y": 5012345.6, "radius_m": 2000, "data_stamp": "<gpkg+dem mtimes>"},
  "entrance": {"broj": 1220, "name": "…", "x": …, "y": …, "lat": …, "lon": …, "z_sb": 512, "z_dmv": 509},
  "admin": {"zupanija": "…", "opcina": "…", "naselje": "…", "naselje_outline": {GeoJSON, WGS84, simplified 10 m}},
  "toponyms": [
    {"id": "…", "name": "Vela draga", "vrsta": "draga", "lat": …, "lon": …,
     "distance_m": 420, "bearing": "SZ", "eligible": true, "reason": null,
     "auto": true, "sb_match": false}
  ],
  "lokalitet": {"sb": "…|null", "auto": ["Vela draga"], "choice": ["…"]|null,
                "effective": ["…"], "source": "operator|sb|geo-rgi|null",
                "sb_unmatched": ["Gornji dolac"]},
  "hillshade": {"png": "hillshade.png", "bounds": [[s, w], [n, e]]} | null,
  "rings_m": [500, 1000, 1500, 2000],
  "notes": ["offline način – …", "DMV pločica RH_ELEV_147 nije preuzeta – …"]
}
```

- **Hit coordinates**: `NamedPlaceHit` gains optional `x`/`y` (EPSG:3765), filled by both RGI paths.
  The fields are optional, so existing callers and tests stay valid.
- WGS84 comes from `pyproj` (3765 → 4326). Distance and bearing are computed in HTRS96 metres
  (Euclidean is exact there). The bearing is one of 8 Croatian points: S, SI, I, JI, J, JZ, Z, SZ.
- `eligible`/`reason` come from the existing `is_topographic_locality_feature()`. `reason` names the
  matched category ("naselje – ide u Najbliže mjesto", "sakralni objekt", "prometnica"…).
- `auto` = what the finder alone picks today. `sb_match` = an SB Lokalitet token that fuzzy-matches
  the hit (`fuzzy_best_match`, cutoff 85). SB tokens that match no hit go to `sb_unmatched`.
- **Freshness**: if `inputs` (point, radius, data stamp) match, the cache is reused. Otherwise it is
  regenerated. One code path serves both the CLI and the page.

### 5.2 Hillshade: `geo/hillshade.py`

1. Window = entrance ± 4 km (covers the 2 km ring with margin). Find the covering tiles from the
   EL-COV index (`elevation.parse_tile_index`). Missing tiles are fetched unless `--offline`, in which
   case a note is added and the hillshade is `null`.
2. Mosaic the covering tiles for the window (`rasterio.merge` with `bounds`, first valid value wins,
   so seams and holes heal), padded by 2 cells for the gradient.
3. Reproject the DEM window to **EPSG:3857 at ≈ 8 m/px**, bilinear, which smooths the 20 m steps.
   Then shade there with ground-metre spacing (pixel size × cos φ).
4. *(as built)* Smooth first (σ ≈ 28 m, NaN-aware box passes), because the DMV's own 20 m grid
   carries faint ~500 m block seams and triangle facets. Then shade with **one light from 315°**
   (altitude 45°, z 1.5). The planned multidirectional shade was tried on SB 1220 over TK25 and read
   washed out.
5. Encode it as **black with alpha**: `alpha = clip((flat − shade) · k)`, where flat ground is
   transparent and nodata/sea is alpha 0. Compositing black at alpha *a* is mathematically the same as a
   multiply blend, so it darkens TK25 the way a GIS hillshade does. It needs no CSS
   `mix-blend-mode`, which would not blend across Leaflet's panes anyway because each pane is its
   own stacking context. The page's opacity slider scales it.
6. Output ≈ 1000 × 1000 px PNG with the bounds in lat/lon. Leaflet's `L.imageOverlay` stretches it
   linearly in 3857, which is correct because the PNG is a 3857 grid.

The per-tile precompute was considered and rejected: a cave window costs 11 ms, while a pyramid adds
artifacts, a second cache and seam logic. If pan-anywhere relief is wanted later, the same function
over a whole tile takes < 1 s. That goes to the backlog.

### 5.3 Dashboard: the 4G tab

```
┌ 4G – Geo ───────────────────────────────────────────────────────────────────────┐
│ ▸ JEDNOKRATNO – Preuzmi geo podatke  [✓ geo paket] [✓ granice] [✓ RGI] [✓ DMV 6] │  ← folded <details>
├─────────────────────────────────────────────────────────┬───────────────────────┤
│  [TK25 ▾] [sjenčanje ▬▬▬○ 60 %]          ⟳ Osvježi      │ LOKALITET U OSZ-u     │
│                                                         │ Vela draga, Dolac     │
│      ·Brdo (naselje)                                    │ [tvoj izbor] [SB: –]  │
│              ◯ Dolac · 870 m I                          │ [Spremi] [Automatski] │
│   ● Vela draga · 420 m SZ                               ├───────────────────────┤
│        ╲ 420 m          ┄┄ 1,5 km ┄┄                    │ ☑ Vela draga   420 SZ │
│         ★ SB 1220 Jama …                                │ ☐ Dolac        870 I  │
│                                                         │ ☐ Glavica     1240 J  │
│                               ┄┄┄ 2 km ┄┄┄              │ ─ neprikladni (3) ▸ ─ │
│  0 ─── 500 m                                    N ↑     │ SB: „Gornji dolac“ –  │
│                                                         │  nema u RGI (2 km)    │
├─────────────────────────────────────────────────────────┴───────────────────────┤
│ HTRS96 X/Y · φ/λ · Kota SB 512 / DMV 509 · Županija · Općina · Najbliže mjesto  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

**Folded panel.** The catalog group is renamed `"Jednokratno"` → `"JEDNOKRATNO – Preuzmi geo
podatke"`. `TOP_GROUPS` becomes a small registry `{group: {kind, load, chips, hint}}`, so 3N's
setup, 3N's Dijagnostika and 4G's panel share `topPanel()`. Chips come from a new in-process
**stdlib** status (`gui/geo_status.py`). It checks file existence only, uses `find_spec` for the
`[geo]` extra and imports nothing heavy:

| key | states → chip |
|---|---|
| `extra` | ok `✓ geo paket` · missing `✗ geo paket nije instaliran` |
| `admin` | ok `✓ granice` · missing `✗ granice` |
| `rgi` | ok `✓ RGI toponimi` · missing `✗ RGI toponimi` |
| `dem` | `✓ DMV (n pločica)` · index missing `✗ DMV indeks` · 0 tiles `↓ DMV nije preuzet` |

As with 3N, the panel opens by itself while something is missing, remembers the user's choice, and
re-polls after a job finishes (`onJobDone`).

**Map** (new `static/geomap.js`, loaded after `app.js`; vendored `static/vendor/leaflet/`):
- **Layers** (D5): TK25 WMS, plus *Bez podloge* (paper colour) as the offline fallback. Overlays: *Sjenčanje (DMV)*
  in its own pane under the markers, with a 0–100 % opacity slider (remembered via `store()`),
  *Krugovi udaljenosti*, and *Naselje (granica)*. Plus `L.control.scale({imperial:false})` and a north
  arrow.
- **Offline**: if the first base tiles error, the map switches to *Bez podloge* with a line saying so.
  The hillshade then *is* the base map. Everything it needs is local.
- **Entrance**: a star in the society's yellow (`#EBAF01`) with a black outline and the permanent label
  `SB 1220 <ime>`.
- **Distance rings**: 500 m, 1 km, **1,5 km**, labelled "granica automatskog izbora", and 2 km,
  labelled "radijus pretrage". Distances use a decimal comma.
- **Toponyms**, three visual classes. Distance and direction are always in the label, so "proximity"
  can be read without a ruler:
  - **chosen for Lokalitet**: filled accent marker, **bold** permanent label `Vela draga · 420 m SZ`,
    a dashed **leader line** from the entrance with the distance at its midpoint;
  - **eligible, not chosen**: hollow marker, normal label;
  - **unsuitable**: small grey dot, label on hover only, tooltip with `reason`. They are hidden
    behind the list's "neprikladni (n)" fold unless shown.
- **Label decluttering**: permanent labels for the chosen hits and the nearest 8 eligible hits. Others
  appear on hover or from zoom ≥ 16.
- **Sidebar list**: grouped by scale tier (*Mikro – do 2 km*, *Lokalno – do 5 km*, *Regionalno*;
  §5.5), sorted by distance within a group, with a checkbox, name, type and `420 m SZ`. Hovering a row
  highlights its marker and the other way round. **Clicking a marker toggles its checkbox.** The
  Lokalitet strip above the list updates live and shows a source badge (*tvoj izbor* / *SB* /
  *automatski (RGI)*) and the SB value for comparison. `sb_unmatched` tokens appear as ticked
  free-text rows, so an SB name absent from RGI is not silently dropped.
- **Spremi izbor** → `POST geo-lokalitet {broj, names, point}`. **Automatski** deletes the file. Both
  are confirmed writes, like the mapping page.

**Server** (stdlib only, no geo imports):
- `GET geo-status` — the chips (TTL-cached like `csurvey-status`).
- `GET geo-map?broj=N` — returns `map.json` if it exists, plus `stale: true` when the cave's SB X/Y
  ≠ `inputs`. The page then starts the `geo-map` action as an ordinary job (≈ 4 s cold, streamed
  to the console) and redraws on `onJobDone`. `geo-map` is a new catalog action, hidden from the
  card grid.
- `GET geo-hillshade?broj=N` — serves `runs/geo/SB_<broj>/hillshade.png` through the existing path guard.
- `POST geo-lokalitet` — writes or deletes `lokalitet-objekt.json` in the cave's leaf.

### 5.4 The choice file and 4O

`lokalitet-objekt.json`:

```json
{"version": 1, "lokalitet": ["Vela draga", "Dolac"],
 "items": [{"name": "Vela draga", "rgi_id": "…", "distance_m": 420}],
 "point": {"x": 345678.1, "y": 5012345.6}, "saved": "2026-12-01T16:20:00"}
```

- The tolerant reader lives in `geo/locality_choice.py`, because 4G owns the semantics. Junk, a
  missing file or an empty list means *no choice* plus a note. 4O imports it. The stdlib server writes
  with plain `json`, so it does not need the reader.
- `prefill._resolve_fields`: a choice that is present gives `lokalitet` with source `"operator"`. If
  it differs from SB, an `SBUpdate` goes into `dopune-sb.csv`. **`merge_locality` is skipped for
  source `operator`**, otherwise an old OSZ's tokens would come back after the operator unticked them.
- If the choice's `point` ≠ the current SB X/Y (more than 5 m), the choice is still used, with a note:
  "izbor lokaliteta napravljen za drugu točku ulaza – provjeri na karti". The map shows the same warning.
- `workflow.py`: a choice file newer than the cave's OSZ makes `osz-prefill` **stale**, with the note
  "lokalitet promijenjen – ponovi Pripremi OSZ".
- `geo locate` prints the choice and its precedence too, so the debug command never disagrees with the OSZ.

### 5.5 Scale tiers and regional names

RGI gives points with no extent (§2), so "how far" only means something for small features. D3 is
built on **scale tiers** derived from `vrstaobiljezja`. They live in a new `geo/scale_tiers.py`: a
hand-kept keyword → tier map, substring-matched on accent-folded text, in the same style as
`_NON_LOCALITY_VRSTA_KEYWORDS`. An unknown type counts as tier 1.

| Tier | RGI types (examples) | Where candidates come from | What the distance means |
|---|---|---|---|
| **1 mikro** | `ponikva, vrtača, do, dolac…`, `vrh`, `brijeg`, `brežuljak`, `uvala`, `rudina`, `livada`, `oranica`, `pašnjak`, `kosa`, `greda`, `lokva`, `vrelo, izvor`, `jama`, `spilja`, `pećina` | the RGI radius query, 2 km (today's) | ≈ distance to the feature. Labelled `420 m SZ` |
| **2 lokalno** | `dio planine`, `dio gore`, `brdo`, `dolina, draga`, `udolina`, `zaravan, visoravan`, `polje`, `kamenjar`, named forests (`… šuma`) | the same query, widened to 5 km for these types only | approximate. Labelled `≈ 3,2 km` |
| **3 regionalno** | `planina`, `gora`, `planinski lanac`, `polje u kršu`, `otok`, `poluotok`, `otočna skupina`, `područje`, `park prirode`, `nacionalni park`, `značajni krajobraz`, `morski predio` | sources a–d below | **none**. The point is only a label anchor. Shown grey: `točka imena 23 km` |

**Regional candidates (tier 3)**, from most to least certain:

- **a. Island (extent-backed).** The cave is on the same land mass as an `otok` point.
  - Land masses are the connected components of the union of `naselja.gpkg`. They are computed once
    by `fetch-data` into `data/geo/kopno.gpkg`, and each component is named by the `otok` point(s)
    inside it.
  - Deterministic and offline. Covers Krk, Cres, Brač, Hvar…
- **b. Protected area (extent-backed).** A *park prirode*, *nacionalni park* or *značajni krajobraz*
  polygon contains the cave. Its name, with the "PP"/"NP" prefix stripped, is matched to the RGI
  tier-3 name ("PP Velebit" → Velebit).
  - Source: the open protected-areas dataset (MINGOR/Bioportal WFS). The **endpoint and licence are
    unverified**; T11 checks them.
  - Coverage is partial: Velebit, Učka, Biokovo, Papuk, Medvednica, Žumberak, Dinara and Lastovo are
    covered. Ćićarija, the Kapelas and Svilaja are not.
- **c. SB neighbours (D9).** Caves in SB within 3 km whose Lokalitet holds a token that fuzzy-matches
  a tier-3 RGI name. Offered with the count, e.g. `Velebit – 8/11 susjednih objekata`.
  - This is the society's own knowledge. It fills the gaps that (b) leaves.
- **d. Nearest tier-3 points within 30 km**, from the offline gpkg filtered by tier. Offered sorted by
  distance with the note *provjeri* and **never auto-picked**, because a point says nothing about
  whether the cave is on that mountain.

**Order when saved** (D3): tier 1 → 2 → 3. Within tiers 1–2 by distance; within tier 3 by source
(a > b > c > d). Example: `Vodeni dolac, Crni kuk, Velebit`. Reordering by hand (drag) goes to the backlog.

**On the map**:
- Tiers 1–2 are drawn at their points as in §5.3.
- Tier 3 lives in its own sidebar group, *Regionalno*. A chosen tier-3 name is drawn as a faint
  outline of its extent when it has one (island or park boundary), plus a corner label, e.g.
  `Regionalno: Velebit (unutar granice PP Velebit)`.
- Without an extent, the name gets an edge-of-map arrow pointing to its name point, with the distance.

**Automatic Lokalitet (D8)**: today's single tier-1 pick, plus an *extent-backed* tier-3 name
(a or b) if there is one. This changes the prefill for every cave without an SB Lokalitet. They all
get a dopune row, so T9 counts how many caves change and the user looks at the list before it ships.

`map.json` additions per toponym: `"tier": 1|2|3`, `"source": "rgi-radius|kopno|zasticeno-podrucje|sb-susjedi|rgi-regionalno"`,
`"support": "8/11"`, and `"extent"` (simplified GeoJSON) for a and b.

## 6. Risks

1. **Label clutter.** Dense karst toponymy can put 30–60 RGI points within 2 km. Mitigation:
   §5.3 decluttering. T9 checks the densest cave of the sweep.
2. **DGU WMS outages or rate limits.** These are covered by the offline switch. Requests are tiles at
   human pace, never a sweep.
3. **Leaflet is the dashboard's first third-party front-end file.** It is vendored, pinned at 1.9.4
   with its BSD-2 LICENSE, and needs no build step. The 2026-09-24 decision ("stdlib server, plain JS")
   gets an amendment line.
4. **Package data glob.** `"static/*"` does not include `static/vendor/leaflet/*`, so the glob must be
   extended or the prod bundle ships without Leaflet. T5 verifies with the built bundle.
5. **Hillshade look on a 20 m grid** at zoom 17+. The overlay is capped at the map's `maxNativeZoom`
   feel. T2 tunes resolution and z on three real caves.
6. **Precedence change (D1)** touches the SB-wins rule. It needs a design-decisions entry and a test
   proving SB is still never written.
7. **DGU watermarks its WMS** (found 2026-12-01). Every TK25 image, 256 px tiles included, carries a
   faint repeated "GEOPORTAL", in both `TK25` and `TK25_NOVI`. The capabilities list no fees and no
   constraints. It is accepted for now; whether DGU's WMTS is clean is on the backlog.

## 7. Tasks T1…T11

Order and parallelism: **T1 ∥ T2 ∥ T3 ∥ T4** → **T11 ∥ T5** → **T6 → T7** → **T8** → **T9** → **T10**.

**Done 2026-12-01: T1–T4.** As built:
- **T1:** `geo/mapdata.py`, `geo/scale_tiers.py`, `geo map`. Named forests turned out to be tier 1, not 2.
- **T2:** `geo/hillshade.py`. Smoothing plus one light, see §5.2 step 4. The step "rasterio.merge" was
  done as a reproject-per-tile mosaic instead.
- **T3:** `fetch-data` with the DMV step and `--no-dem`; `gui/geo_status.py`; `GET geo-status`.
- **T4:** the `TOP_GROUPS` registry and the 4G panel, checked in the real dashboard (folded with four
  green chips, and opening by itself with `✗ RGI toponimi` when the gpkg was moved aside).
- Tests: `stages/4G-geo/tests/test_geo_mapdata.py`, plus additions to `test_geo_elevation.py` and
  `test_gui.py`. The full suite is 1117 passed.

**Done 2026-12-01 (continued): T5–T9, T11 a/c/d.** As built:
- **T5:** Leaflet 1.9.4 in `gui/static/vendor/leaflet/`. Server endpoints `geo-map` (GET cached,
  POST build), `geo-hillshade` and `geo-lokalitet`. The bundle check passed: `build_bundle` contains
  Leaflet, and prod installs with `pip install -e`, so the package-data globs are not what ships.
- **T6:** `static/geomap.js` as in §5.3, checked in the real dashboard on SB 1220 and SB 266 (Krk).
  Only TK25 and *Bez podloge* are offered (D5). The hillshade window was widened to ±6 km at 10 m/px.
- **T7:** `geo/locality_choice.py`, a tolerant reader/writer.
- **T8:** prefill source `operator`, no old-OSZ re-merge, a dopune correction row, the work-graph
  stale rule, and `geo locate` printing the choice.
- **T11:** `geo/regional.py` covers (a) the island land masses as `otoci.gpkg`, not `kopno.gpkg`, with
  79 islands; (c) SB neighbours; and (d) the nearest regional points. D8 is in the finder.
  **(b) is waiting for the user:** `services.bioportal.hr/wfs`, `dzzpnpis:zasticeno_podrucje_poligoni`,
  331 polygons, EPSG:3765, "Javno dostupno".
- **T9:** 17 caves, no failures. It found bad automatic picks (generic TK25 labels "Jama"/"Škola",
  "dio gradskog naselja", buildings), and the exclusion rules were extended. Impact on OSZs today:
  none, because only 1 of 1,475 SB caves has an empty Lokalitet.
- Not built (backlog): an edge-of-map arrow for far regional names; adding a name typed by hand;
  label decluttering where names collide (Cajtige / Cajtnik on SB 1220).
T1–T5, T7 and T10 are mechanical and can be delegated to cheaper sessions. T2's tuning, T6, T9 and
T11's source check need judgement. Each task ends with `python -m pytest` green on the touched stage's tests.

**T1 – Map data (`geo map`).** Read §2 and §5.1. Add optional `x`/`y` to `NamedPlaceHit`
(models.py:15) and fill them in `RGIClient._parse_response` and `_query_offline`. Create
`geo/mapdata.py`, `build_map_data(settings, broj, offline) -> dict`, which reuses
`LocalityFinder.locate` and adds WGS84, bearing, `eligible/reason`, **`tier`** (new
`geo/scale_tiers.py` per §5.5, with a test that every one of the 269 types in the local gpkg gets a
tier and that the tier-3 list is exactly the one in §5.5), the 5 km query for tier-2 types, `auto`, `sb_match`,
`sb_unmatched`, the naselje outline (simplified, WGS84) and the freshness `inputs`. Add the CLI
`cavedossier geo map <broj> [--offline] [--json]`, which writes `runs/geo/SB_<broj:04d>/map.json` and
prints a summary. Tests use a synthetic gpkg in tmp plus a fake WFS response (hits keep coordinates,
bearing is correct for 8 directions, the cache is reused and then invalidated). Accept: `geo map 1220
--offline` prints sensible hits.

**T2 – Hillshade (`geo/hillshade.py`).** Implement §5.2: window → covering tiles via
`parse_tile_index` → `rasterio.merge` → reproject to 3857 (≈ 8 m/px, bilinear) → multidirectional
shade → black-with-alpha PNG + lat/lon bounds. It is called by `build_map_data`, and `--offline` with a
missing tile gives `hillshade: null` plus a note. Tests: a synthetic cone GeoTIFF in EPSG:3045 (the
lit side is transparent, the shadow side is dark, nodata gives alpha 0, the bounds contain the entrance)
and a two-tile seam mosaic. Accept: PNGs for 3 real caves, one of them on a tile seam (pick one from
the `data/geo/dem` extents), shown to the user as crops.

**T3 – Provisioning and status.** In `provision.fetch_data`, add the DMV step (D7): read SB X/Y for
every cave, convert to TM33, compute the set of covering tiles from the EL-COV index, download the
missing ones, and add `--no-dem`. Add `gui/geo_status.py` (stdlib: file existence + `find_spec`) and
`GET geo-status` in server.py, TTL-cached like `csurvey_status`. Tests: status states on a tmp data
dir, and the tile-set computation on a fake index. Accept: `geo fetch-data` on this machine reports
"n/n DMV pločica prisutno".

**T4 – Folded "JEDNOKRATNO" panel.** Rename the `geo-fetch` group (catalog.py:276). Turn
`TOP_GROUPS` into a registry (`kind`, status loader, chip table, hint) and port 3N's setup and
Dijagnostika to it unchanged. Add the 4G chips from §5.3, auto-open while anything is missing, and
reload after a job. Extend `stages/0P-platform/tests/test_gui.py` (the group exists, `geo-status`
returns the keys). Accept: on a machine with all data the panel is folded with four green chips. After
renaming `rgi_named_places.gpkg` aside it opens with `✗ RGI toponimi`.

**T5 – Leaflet and server endpoints.** Vendor Leaflet **1.9.4** (`leaflet.js`, `leaflet.css`,
LICENSE) into `static/vendor/leaflet/`. Extend `package-data` (risk 4) and add the tags to
`index.html`. Server: `geo-map`, `geo-hillshade` (path guard) and `POST geo-lokalitet` (write or
delete `lokalitet-objekt.json` in the leaf, confirmed write), plus a hidden catalog action `geo-map`.
Tests: endpoint shapes, refusals (unknown cave, path outside the roots, missing token). Accept:
`build_prod.py` (without `--publish`) bundle contains `static/vendor/leaflet/leaflet.js`.

**T6 – The map UI (`static/geomap.js`).** Implement §5.3: layout, layers (TK25 WMS in 3857,
*Bez podloge*), hillshade pane + opacity slider, entrance star, rings, three toponym classes, leader
lines, decluttering, sidebar list with two-way hover, click-to-toggle, the Lokalitet strip with source
badge, the offline switch, and the stale → job → redraw loop. Croatian UI strings use the en dash `–`.
Accept: driven in the real dashboard (the `run` skill) on SB 1220, with screenshots of the TK25 and
offline views shown to the user.

**T7 – Choice reader.** Add `geo/locality_choice.py` (tolerant read, point-moved check) and the tests
(junk JSON, an empty list, BOM, Excel-mangled numbers).

**T8 – 4O integration.** Implement §5.4 in `prefill._resolve_fields`: source `operator`, skip
`merge_locality`, the `SBUpdate` when it differs from SB, the moved-point note. In `workflow.py`, the
`osz-prefill` stale rule. `geo locate` prints the choice. Tests in `stages/4O-osz/tests/`: choice
beats SB, choice beats an old OSZ's extra tokens, no choice file leaves today's behaviour unchanged,
SB is never written. Accept: a prefill `--dry-run` on SB 1220 with a hand-made choice file shows
`Lokalitet … (operator)` and the dopune row.

**T9 – Live validation.** Run `geo map` over ~15 real caves, stratified: coast, inland karst,
a tile seam, a cave inside a naselje, a cave with no RGI hit within 1.5 km, the densest toponymy, an
SB Lokalitet absent from RGI. Log to `runs/<date>-geo-map/RUNLOG.md`. Look at 3 of them in the
dashboard with the user. Every bug becomes a fix plus a test.

**T11 – Regional names (§5.5 a–d).** After T1.
- (a) In `fetch-data`, build `data/geo/kopno.gpkg`: the union of `naselja.gpkg`, exploded into
  connected components, each named by the `otok` RGI points it contains.
- (b) **Check first:** find the official open WFS/download of protected areas (MINGOR/Bioportal) and
  report its URL, licence, CRS and the name field to the user. Only after the user's OK, provision it
  as `zasticena_podrucja.gpkg` and implement name matching to RGI tier 3.
- (c) The SB-neighbours count (3 km, fuzzy cutoff 85).
- (d) Nearest tier-3 points within 30 km.
- Merge (a)–(d) into `map.json` (`source`, `support`, `extent`). Add the D8 auto rule (extent-backed
  a/b only) to `LocalityFinder` so `geo locate`, the map and 4O agree.
- Tests: a synthetic two-island land layer, a park polygon, an SB fixture with neighbours.
- Accept: a cave on Krk gets `Krk (kopno)`, and a Velebit cave gets `Velebit` from (b) or (c).

**T10 – Close-out (`/feature-dev` Phase 4).** 4G README (the map, `geo map`, `fetch-data --no-dem`),
`docs/commands.md`, `docs/design-decisions.md` (D1–D7 with dates, plus the Leaflet amendment, plus the
§3 measurements), `help.js` 4G text, ARCHITECTURE status row, STATUS.md, backlog lines (pan-anywhere
hillshade, exporting the map as a PNG for the dossier, picking Najbliže mjesto if ever wanted). Then
`python tools/pipeline_doctor.py` clean, then `/wrap-up`.

## 8. Definition of done

- [ ] `geo map <broj>` works online and `--offline`, and its cache is reused and invalidated correctly.
- [ ] The 4G tab shows the folded JEDNOKRATNO panel with correct chips, and it opens when data is missing.
- [ ] The map shows the entrance, rings, toponyms with distance and direction, the chosen ones clearly
      marked with leader lines, and the DMV hillshade with adjustable transparency over TK25 /
      no base map.
- [ ] Ticking and unticking updates the Lokalitet live. Saving writes `lokalitet-objekt.json`, and the
      next *Pripremi OSZ* uses it (operator source, dopune row, old-OSZ tokens not re-added).
- [ ] Offline (network unplugged), the map still opens with hillshade + toponyms.
- [ ] The prod bundle contains Leaflet. The pipeline doctor is clean. D1–D7 are recorded in design-decisions.
- [ ] T9 sweep logged, 3 caves reviewed by the user.

## 9. Outputs (fill in on close)

- **Code (so far):** `geo/mapdata.py`, `geo/scale_tiers.py`, `geo/hillshade.py`, `geo/regional.py`,
  `geo/locality_choice.py`, `gui/geo_status.py`, `gui/static/geomap.js` (+ vendored Leaflet);
  `geo map`, `geo fetch-data --no-dem`; 4O prefill reads the choice
- **Decisions:** —
