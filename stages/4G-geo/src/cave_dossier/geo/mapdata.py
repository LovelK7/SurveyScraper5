"""Data behind the 4G locality map: entrance, RGI toponyms, admin context,
DMV hillshade — one ``map.json`` per cave (4G project 0001, T1).

``cavedossier geo map <broj>`` writes ``runs/geo/SB_<broj:04d>/map.json``
(+ ``hillshade.png``) and the dashboard's 4G map draws it. The file is a
cache: it is reused while its ``inputs`` (entrance point, radii, SB's
Lokalitet / Najbliže mjesto, the geo data files' mtimes, the format version)
are unchanged, and rebuilt otherwise.

The finder decisions are NOT re-implemented here: RGI is asked once at the
wider ``LOCAL_RADIUS_M``, and ``LocalityFinder.locate`` gets the
configured-radius subset — so the map, ``geo locate`` and the OSZ prefill
agree on what was picked.

Fail-soft like the finders: no pyproj → no lat/lon (a note; the page then
says the map cannot be drawn), no DEM tile offline → ``hillshade: null``.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from cave_dossier.geo.locality import (
    LocalityFinder,
    auto_lokalitet_names,
    pick_auto_lokalitet,
    split_locality,
    unsuitable_reason,
)
from cave_dossier.geo.models import NamedPlaceHit
from cave_dossier.geo.scale_tiers import MIKRO, TIER_LABELS, tier_of
from cave_dossier.geo.toponym_matcher import fuzzy_best_match

MAP_VERSION = 2   # 2: protected areas + exclusion fixes (2026-12-01)
MAP_JSON = "map.json"
HILLSHADE_PNG = "hillshade.png"

# Tier-2 (lokalno) names are looked for this far — a 'dio planine' or a
# valley a few km away still describes where the cave is. Tier-1 names
# (and unsuitable hits) are shown only within the configured RGI radius.
LOCAL_RADIUS_M = 5_000.0
# Distance rings drawn around the entrance; 1500 = the finder's auto-pick
# limit (_LOCALITY_APPEND_RADIUS_M), 2000 = the default RGI radius.
RINGS_M = (500, 1000, 1500, 2000)
# Same cutoff the finder uses to call an SB Lokalitet token a known name.
_SB_MATCH_CUTOFF = 85.0
# The naselje outline is context only — 10 m simplification keeps it small.
_OUTLINE_SIMPLIFY_M = 10.0

_BEARINGS = ("S", "SI", "I", "JI", "J", "JZ", "Z", "SZ")


@dataclass
class CaveInputs:
    """What the map needs from the cave's SB row."""

    broj: int
    name: str
    x: float
    y: float
    sb_lokalitet: str | None = None
    sb_najblize_mjesto: str | None = None
    z_sb: float | None = None


def bearing_label(dx: float, dy: float) -> str:
    """8-point Croatian compass direction of (dx east, dy north)."""
    angle = math.degrees(math.atan2(dx, dy)) % 360.0
    return _BEARINGS[int((angle + 22.5) // 45) % 8]


def map_dir(broj: int) -> Path:
    from cave_dossier.core.paths import workspace

    return workspace("runs", "geo", f"SB_{broj:04d}")


# ── building ─────────────────────────────────────────────────────────
def build_map_data(
    cave: CaveInputs,
    *,
    rgi_client,
    admin_lookup,
    finder_radius_m: float,
    elevation_finder=None,
    hillshade: Callable[[float, float, list[str]], dict | None] | None = None,
    choice=None,
    regional_lookup=None,
    neighbours: list[tuple[float, float, str]] | None = None,
) -> dict:
    """The map.json content for one cave. Collaborators are injected so the
    tests run on stubs; ``produce`` wires the real ones."""
    notes: list[str] = []
    to_wgs84 = _wgs84_transformer(notes)

    wide = rgi_client.query_nearby(cave.x, cave.y,
                                   radius_m=max(LOCAL_RADIUS_M, finder_radius_m))
    subset = [h for h in wide if h.distance_m is None or h.distance_m <= finder_radius_m]
    finding = LocalityFinder(rgi_client, admin_lookup, regional_lookup).locate(
        cave.x, cave.y,
        sb_lokalitet=cave.sb_lokalitet,
        sb_najblize_mjesto=cave.sb_najblize_mjesto,
        hits=subset,
    )
    notes.extend(finding.notes)

    auto_hit = pick_auto_lokalitet(subset)
    sb_tokens = split_locality(cave.sb_lokalitet) if cave.sb_lokalitet else []

    toponyms = []
    for hit in wide:
        item = _toponym(hit, cave, finder_radius_m, auto_hit, sb_tokens, to_wgs84)
        if item is not None:
            toponyms.append(item)

    extent_names: list[str] = []
    if regional_lookup is not None:
        island = regional_lookup.island(cave.x, cave.y)
        areas = regional_lookup.protected_areas(cave.x, cave.y)
        backed = ([island] if island is not None else []) + areas
        extent_names = [c.name for c in backed]
        regional = (backed
                    + regional_lookup.from_neighbours(cave.x, cave.y, neighbours or [])
                    + regional_lookup.nearest_regional(cave.x, cave.y))
        _merge_regional(toponyms, regional, cave, sb_tokens, to_wgs84, notes)
    auto_names = auto_lokalitet_names(subset, extent_names)
    folded_auto = {_fold(n) for n in auto_names}
    for item in toponyms:
        if item["tier"] == 3 and _fold(item["name"]) in folded_auto:
            item["auto"] = True

    names = [t["name"] for t in toponyms]
    sb_unmatched = [tok for tok in sb_tokens
                    if fuzzy_best_match(tok, names, score_cutoff=_SB_MATCH_CUTOFF) is None]
    chosen = {_fold(n) for n in choice.names} if choice is not None else set()
    for item in toponyms:
        item["chosen"] = _fold(item["name"]) in chosen
    if choice is not None:
        # D1 (user, 2026-12-01): the operator's map choice outranks SB.
        effective, source = list(choice.names), "operator"
        if choice.moved_from(cave.x, cave.y):
            notes.append("Izbor lokaliteta napravljen je za drugu točku ulaza – provjeri na karti.")
    elif sb_tokens:
        effective, source = sb_tokens, "sb"
    elif auto_names:
        effective, source = list(auto_names), "geo-rgi"
    else:
        effective, source = [], None

    entrance = {"broj": cave.broj, "name": cave.name, "x": round(cave.x, 1),
                "y": round(cave.y, 1), "z_sb": cave.z_sb, "z_dmv": None,
                **_latlon(to_wgs84, cave.x, cave.y)}
    if elevation_finder is not None:
        kota = elevation_finder.kota(cave.x, cave.y)
        entrance["z_dmv"] = kota.elevation_m
        notes.extend(kota.notes)

    admin = {"zupanija": finding.zupanija, "opcina": finding.grad_opcina,
             "naselje": finding.najblize_mjesto if finding.najblize_mjesto_source == "geo-admin" else None,
             "najblize_mjesto": finding.najblize_mjesto,
             "najblize_mjesto_source": finding.najblize_mjesto_source,
             "naselje_outline": _outline(admin_lookup, cave, to_wgs84, notes)}

    return {
        "version": MAP_VERSION,
        "entrance": entrance,
        "admin": admin,
        "toponyms": toponyms,
        "lokalitet": {
            "sb": cave.sb_lokalitet,
            "auto": auto_names,
            "choice": ({"names": choice.names, "saved": choice.saved}
                       if choice is not None else None),
            "effective": effective,
            "source": source,
            "sb_unmatched": sb_unmatched,
        },
        "hillshade": hillshade(cave.x, cave.y, notes) if hillshade is not None else None,
        "radius_m": {"mikro": finder_radius_m, "lokalno": LOCAL_RADIUS_M},
        "rings_m": list(RINGS_M),
        "rgi": {"offline_fallback": finding.rgi_offline_fallback,
                "available": finding.rgi_available},
        "notes": _unique(notes),
    }


def _toponym(hit: NamedPlaceHit, cave: CaveInputs, finder_radius_m: float,
             auto_hit: NamedPlaceHit | None, sb_tokens: list[str], to_wgs84) -> dict | None:
    if not hit.geografskoime:
        return None
    tier = tier_of(hit.vrstaobiljezja)
    reason = unsuitable_reason(hit.vrstaobiljezja, hit.geografskoime)
    distance = hit.distance_m
    # Small names and unsuitable ones only near the entrance; lokalno and
    # regionalno ones out to LOCAL_RADIUS_M (the wide query's radius).
    near_only = tier == MIKRO or reason is not None
    if near_only and distance is not None and distance > finder_radius_m:
        return None
    item = {
        "id": hit.identifikator,
        "name": hit.geografskoime,
        "vrsta": hit.vrstaobiljezja,
        "tier": tier,
        "tier_label": TIER_LABELS[tier],
        "distance_m": round(distance) if distance is not None else None,
        "bearing": None,
        "eligible": reason is None,
        "reason": reason,
        "auto": auto_hit is not None and hit is auto_hit,
        "sb_match": any(fuzzy_best_match(tok, [hit.geografskoime],
                                         score_cutoff=_SB_MATCH_CUTOFF) is not None
                        for tok in sb_tokens),
        "source": "rgi-radius",
        "x": round(hit.x, 1) if hit.x is not None else None,
        "y": round(hit.y, 1) if hit.y is not None else None,
        "lat": None,
        "lon": None,
    }
    if hit.x is not None and hit.y is not None:
        item["bearing"] = bearing_label(hit.x - cave.x, hit.y - cave.y)
        item.update(_latlon(to_wgs84, hit.x, hit.y))
    return item


# Regional sources, most certain first (regional.py): an island the cave is
# on beats SB's neighbours, which beat a bare nearby RGI point.
_REGIONAL_RANK = {"otok": 0, "zasticeno-podrucje": 1, "sb-susjedi": 2, "rgi-radius": 3,
                  "rgi-regionalno": 4}


def _merge_regional(toponyms: list[dict], candidates, cave: CaveInputs,
                    sb_tokens: list[str], to_wgs84, notes: list[str]) -> None:
    """Add regional candidates as tier-3 rows, one row per name: a name
    already listed from the radius query takes the better source (and the
    extent / support) instead of appearing twice."""
    for cand in candidates:
        existing = [t for t in toponyms if t["tier"] == 3 and _fold(t["name"]) == _fold(cand.name)]
        extent = _extent_geojson(cand.extent, to_wgs84, notes) if cand.extent is not None else None
        if existing:
            row = min(existing, key=lambda t: t["distance_m"] if t["distance_m"] is not None else 1e12)
            if _REGIONAL_RANK.get(cand.source, 9) < _REGIONAL_RANK.get(row["source"], 9):
                row["source"] = cand.source
                if cand.extent is not None:
                    row["vrsta"] = cand.vrsta or row["vrsta"]
            row["support"] = row.get("support") or cand.support
            row["extent"] = row.get("extent") or extent
            for other in existing:
                if other is not row:
                    toponyms.remove(other)
            continue
        item = {
            "id": f"{cand.source}:{cand.name}", "name": cand.name, "vrsta": cand.vrsta,
            "tier": 3, "tier_label": TIER_LABELS[3],
            "distance_m": round(cand.distance_m) if cand.distance_m is not None else None,
            "bearing": None, "eligible": True, "reason": None, "auto": False,
            "sb_match": any(fuzzy_best_match(tok, [cand.name], score_cutoff=_SB_MATCH_CUTOFF)
                            is not None for tok in sb_tokens),
            "source": cand.source, "support": cand.support, "extent": extent,
            "x": round(cand.x, 1) if cand.x is not None else None,
            "y": round(cand.y, 1) if cand.y is not None else None, "lat": None, "lon": None,
        }
        if cand.x is not None and cand.y is not None:
            item["bearing"] = bearing_label(cand.x - cave.x, cand.y - cave.y)
            item.update(_latlon(to_wgs84, cand.x, cand.y))
        toponyms.append(item)
    toponyms.sort(key=lambda t: (t["tier"],
                                 _REGIONAL_RANK.get(t["source"], 9) if t["tier"] == 3 else 0,
                                 t["distance_m"] if t["distance_m"] is not None else 1e12))


def _extent_geojson(geometry, to_wgs84, notes: list[str]) -> dict | None:
    if to_wgs84 is None:
        return None
    try:
        from shapely.geometry import mapping
        from shapely.ops import transform

        return _rounded(mapping(transform(to_wgs84.transform, geometry)))
    except Exception as exc:  # noqa: BLE001
        notes.append(f"Granica regionalnog imena nije nacrtana: {exc}")
        return None


def _wgs84_transformer(notes: list[str]):
    try:
        from pyproj import Transformer
    except ImportError:
        notes.append("pyproj nije instaliran (extra [geo]) – karta se ne može nacrtati.")
        return None
    return Transformer.from_crs("EPSG:3765", "EPSG:4326", always_xy=True)


def _latlon(to_wgs84, x: float, y: float) -> dict:
    if to_wgs84 is None:
        return {"lat": None, "lon": None}
    lon, lat = to_wgs84.transform(x, y)
    return {"lat": round(lat, 6), "lon": round(lon, 6)}


def _outline(admin_lookup, cave: CaveInputs, to_wgs84, notes: list[str]) -> dict | None:
    getter = getattr(admin_lookup, "naselje_geometry", None)
    if getter is None or to_wgs84 is None:
        return None
    try:
        geometry = getter(cave.x, cave.y)
        if geometry is None:
            return None
        from shapely.geometry import mapping
        from shapely.ops import transform

        simple = geometry.simplify(_OUTLINE_SIMPLIFY_M, preserve_topology=True)
        return _rounded(mapping(transform(to_wgs84.transform, simple)))
    except Exception as exc:  # noqa: BLE001 — context only, fail-soft
        notes.append(f"Granica naselja nije nacrtana: {exc}")
        return None


def _rounded(value):
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, (list, tuple)):
        return [_rounded(v) for v in value]
    if isinstance(value, dict):
        return {k: _rounded(v) for k, v in value.items()}
    return value


def _fold(text: str) -> str:
    from cave_dossier.geo.toponym_matcher import normalize_for_matching

    return normalize_for_matching(text)


def _unique(items: list[str]) -> list[str]:
    seen: list[str] = []
    for item in items:
        if item not in seen:
            seen.append(item)
    return seen


# ── the cache ────────────────────────────────────────────────────────
def cache_inputs(cave: CaveInputs, settings, choice=None, neighbours=None) -> dict:
    """What map.json was made from; a change in any of it means rebuild."""
    data_dir = Path(settings.geo_data_dir)
    neighbours_key = sorted([round(x), round(y), lok] for x, y, lok in neighbours or [])
    stamp = {}
    for name in ("rgi_named_places.gpkg", "naselja.gpkg", "otoci.gpkg", "zasticena_podrucja.gpkg"):
        path = data_dir / name
        stamp[name] = int(path.stat().st_mtime) if path.exists() else None
    return {
        "version": MAP_VERSION,
        "x": round(cave.x, 1),
        "y": round(cave.y, 1),
        "radius_m": float(settings.geo_rgi_radius_m),
        "local_radius_m": LOCAL_RADIUS_M,
        "sb_lokalitet": cave.sb_lokalitet,
        "sb_najblize_mjesto": cave.sb_najblize_mjesto,
        "z_sb": cave.z_sb,
        "choice": [choice.names, choice.saved] if choice is not None else None,
        "neighbours": neighbours_key,
        "data": stamp,
    }


def read_cached(out_dir: Path) -> dict | None:
    try:
        return json.loads((out_dir / MAP_JSON).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def is_fresh(cached: dict | None, inputs: dict, *, offline: bool) -> bool:
    """Cached data answers when made from the same inputs — and, online,
    only if it has its hillshade (an offline run may have lacked the tile)."""
    if not cached or cached.get("inputs") != inputs:
        return False
    return cached.get("hillshade") is not None or offline


def produce(settings, cave: CaveInputs, *, offline: bool = False,
            force: bool = False, choice=None,
            neighbours: list[tuple[float, float, str]] | None = None) -> tuple[dict, bool, Path]:
    """(map data, came from cache?, its folder) — builds and writes when stale."""
    from cave_dossier.geo import elevation as elevation_mod
    from cave_dossier.geo import hillshade as hillshade_mod
    from cave_dossier.geo.admin_lookup import AdminLookup
    from cave_dossier.geo.regional import RegionalLookup
    from cave_dossier.geo.rgi_client import RGIClient, RGIClientConfig

    out_dir = map_dir(cave.broj)
    inputs = cache_inputs(cave, settings, choice, neighbours)
    cached = read_cached(out_dir)
    if not force and is_fresh(cached, inputs, offline=offline):
        return cached, True, out_dir  # type: ignore[return-value]

    out_dir.mkdir(parents=True, exist_ok=True)
    elevation_finder = elevation_mod.build_finder(settings, offline=offline)

    def shade(x: float, y: float, notes: list[str]) -> dict | None:
        return hillshade_mod.render(elevation_finder, x, y, out_dir / HILLSHADE_PNG, notes)

    data = build_map_data(
        cave,
        rgi_client=RGIClient(RGIClientConfig(radius_m=settings.geo_rgi_radius_m,
                                             offline_dir=settings.geo_data_dir,
                                             offline=offline)),
        admin_lookup=AdminLookup(settings.geo_data_dir),
        finder_radius_m=float(settings.geo_rgi_radius_m),
        elevation_finder=elevation_finder,
        hillshade=shade,
        choice=choice,
        regional_lookup=RegionalLookup(settings.geo_data_dir),
        neighbours=neighbours,
    )
    data["inputs"] = inputs
    (out_dir / MAP_JSON).write_text(json.dumps(data, ensure_ascii=False, indent=1),
                                    encoding="utf-8")
    return data, False, out_dir
