# 4G — Geo

**Where a cave is, administratively and vertically.** Two finders over open
Croatian government data, consumed by both 4O-osz and 4S-sastavnica, and a
locality map in the dashboard where the operator decides the OSZ's Lokalitet.

## What it does

- **Locality finder** — županija / grad-općina / najbliže mjesto / lokalitet for
  a point, from the DGU administrative boundary GeoPackages plus the RGI
  gazetteer of named places.
- **Elevation finder** — *Kota ulaza* from DGU's open INSPIRE EL-COV elevation
  grid, compared against SB's own `Z` value.
- **Locality map** (dashboard, 4G tab) — the entrance on DGU TK25 with a DMV
  hillshade, the RGI names around it, and the names that go into Lokalitet.
  Ticking names and pressing *Spremi izbor* saves the choice for the OSZ.

## Commands

```powershell
cavedossier geo fetch-data      # provision data/geo -- once per machine
cavedossier geo fetch-data --no-dem   # ...without the DMV tiles under every SB cave
cavedossier geo locate 1220     # what the locality finder says for one cave
cavedossier geo kota 1220       # what the elevation finder says vs SB's Z
cavedossier geo map 1220        # the locality map's data -> runs/geo/SB_1220/
cavedossier geo map 1220 --force --json   # rebuild, print the JSON
```

`locate` and `kota` are **debug commands**: they feed nothing and change
nothing. They exist so you can check what the finders would say before trusting
them inside an OSZ prefill. `locate` also prints a saved map choice, because
that choice is what the OSZ will use.

`map` writes `map.json` and `hillshade.png` into `runs/geo/SB_<broj>/`. These
are the data behind the dashboard's map, and they are reused while the
entrance, SB's Lokalitet, the saved choice, the neighbouring caves and the
data files are unchanged. Every command takes `--offline`.

## The locality map

The 4G tab opens with the folded **Jednokratno – Preuzmi geo podatke** panel.
Its chips (geo paket / granice / RGI toponimi / DMV) say whether this computer
has the data, and the panel opens by itself while anything is missing. With a
cave chosen, the map follows.

- **Names by scale tier.** RGI stores every name as one point with no extent,
  so distance only means something for small features:
  - *mikro* (vrh, dolac, uvala…): within 2 km, with distance and direction;
  - *lokalno* (dio planine, brdo, draga…): within 5 km;
  - *regionalno* (planina, otok, polje u kršu…): offered for a reason, not a
    distance. The reasons are the island the cave is on, a park or značajni
    krajobraz whose boundary contains it (Bioportal), the Lokalitet of SB caves
    within 3 km, or the nearest regional RGI points within 30 km.
- **What goes into Lokalitet.** The operator's saved choice
  (`lokalitet-objekt.json` in the cave's `SB_` folder) beats SB, and SB beats
  the automatic pick. The automatic pick is the closest suitable mikro name
  within 1.5 km, plus the island and the protected areas containing the cave. Names are written
  from small to regional, e.g. `Vodeni dolac, Crni kuk, Velebit`.
  - SB is never written. A choice that differs from SB becomes a correction row
    in `dopune-sb.csv` at the next *Pripremi OSZ*. Until then the work graph
    shows the OSZ as stale.
- **Never picked automatically:** settlements (they belong in Najbliže mjesto),
  churches and monuments, roads, buildings, and generic TK25 labels such as
  "Jama" or "Škola". The operator may still tick them, and the list shows why
  each is unsuitable.
- **Offline:** if TK25 cannot be reached the map shows the hillshade without a
  base map. Everything else is local.

## How it works

`fetch-data` provisions the gitignored `data/geo/` at the workspace root:
- the boundary GeoPackages;
- the RGI gazetteer;
- `otoci.gpkg`, the island land masses: the union of the naselja polygons,
  named by RGI's `otok` points;
- `zasticena_podrucja.gpkg`: parks and značajni krajobrazi from the Bioportal
  WFS;
- the DEM tiles under every SB cave with coordinates (19 tiles, about 650 MB,
  in December 2026). A cave outside them still gets its tile lazily, on first
  use.

Every dataset is **regenerable from open services by that one command**, which
is what lets a prod machine be provisioned by running it once or by copying the
ready-made bundle from the Drive.

The hillshade is made per cave from the DEM tiles. It covers ±6 km at 10 m/px,
smoothed first because the DMV grid has faint block seams, and is shaded by one
light from the north-west. It is written as a transparent PNG that darkens the
base map.

Precedence matters: **SB wins**, except where the operator decided on the map.
Where SB already holds a value, the finder's result is offered as a *supplement*
(`dopune-sb.csv`), never silently substituted.

Every import here is lazy. A base install without the `[geo]` extra works fine;
the finders simply report "unavailable" rather than crashing an OSZ prefill.

## Why it is its own stage

It was written as "the `geo/` modules of the OSZ builder", but both 4O-osz and
4S-sastavnica consume it, and its dataset has its own provisioning lifecycle.
It is not the OSZ builder's private helper.

## Where things are

- Code: [`src/cave_dossier/geo/`](src/cave_dossier/geo/). The map's data is in
  `mapdata.py`, `scale_tiers.py`, `regional.py` (islands, protected areas,
  SB neighbours) and `hillshade.py`, and the
  saved choice in `locality_choice.py`. The page is
  [`gui/static/geomap.js`](../0P-platform/src/cave_dossier/gui/static/geomap.js),
  with Leaflet 1.9.4 vendored beside it. The panel's status is
  [`gui/geo_status.py`](../0P-platform/src/cave_dossier/gui/geo_status.py)
- Work in progress: [projects/](projects/), with the locality map as
  [0001](projects/0001-locality-map/brief.md)
- Tests: [`tests/`](tests/)
- Data (gitignored, regenerable): `data/geo/` at the workspace root — provenance
  and licences in [`data/README.md`](../../data/README.md)
- Why: [`docs/design-decisions.md`](../../docs/design-decisions.md#4g-locality-map-a-web-map-lokalitet-by-scale-tier-2026-12-01)

## Status

Operational. The locality map is dev-only until the next `/publish`.
