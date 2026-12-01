"""Regional names for Lokalitet (4G project 0001, T11).

RGI gives every name as one point with no extent, so "Velebit" cannot be
found by distance (scale_tiers.py). Regional candidates come from elsewhere,
most certain first (user decisions 2026-12-01):

a. **The island the cave is on** — extent-backed. ``otoci.gpkg`` holds the
   land masses of the DGU naselja polygons (they follow the coastline:
   Krk's comes out at 406.7 km², the real island ~405) that contain an RGI
   ``otok`` point, named by it. Built once by ``geo fetch-data``.
b. A protected area containing the cave — extent-backed; source still to be
   confirmed with the user (brief §5.5 b), not built.
c. **SB's neighbouring caves** — caves within ``NEIGHBOUR_RADIUS_M`` whose
   Lokalitet holds a token matching a regional RGI name; offered with the
   count, never auto-picked (D9).
d. **The nearest regional RGI points** within ``REGIONAL_RADIUS_M`` —
   offered with a "check" note, never auto-picked.

Only (a) and (b) may enter the automatic Lokalitet (D8). Fail-soft: no
geopandas, no file → no candidates, never an error.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from pathlib import Path

from cave_dossier.geo.scale_tiers import REGIONAL_TYPE_NAMES
from cave_dossier.geo.toponym_matcher import fuzzy_best_match, normalize_for_matching

ISLANDS_GPKG = "otoci.gpkg"
NEIGHBOUR_RADIUS_M = 3_000.0
REGIONAL_RADIUS_M = 30_000.0
# How many of the nearest regional points (d) are offered.
NEAREST_REGIONAL = 5
_TOKEN_CUTOFF = 85.0
# Small sea gaps between neighbouring naselja polygons would split an island
# into pieces; a 5 m buffer closes them before the union.
_UNION_BUFFER_M = 5.0
_OUTLINE_SIMPLIFY_M = 50.0

logger = logging.getLogger(__name__)


@dataclass
class RegionalCandidate:
    name: str
    source: str                  # "otok" | "sb-susjedi" | "rgi-regionalno"
    vrsta: str | None = None
    x: float | None = None       # the RGI label point, EPSG:3765, when known
    y: float | None = None
    distance_m: float | None = None
    support: str | None = None   # "8/11" for sb-susjedi
    extent: object | None = None  # shapely geometry for extent-backed sources
    notes: list[str] = field(default_factory=list)

    @property
    def extent_backed(self) -> bool:
        return self.source == "otok"


class RegionalLookup:
    """Lazy, fail-soft access to the island polygons and regional RGI points."""

    def __init__(self, data_dir: Path | None) -> None:
        self.data_dir = Path(data_dir) if data_dir is not None else None
        self._islands = None
        self._regional = None

    # (a) ─────────────────────────────────────────────────────────────
    def island(self, x: float, y: float) -> RegionalCandidate | None:
        gdf = self._load("_islands", ISLANDS_GPKG)
        if gdf is None:
            return None
        try:
            from shapely.geometry import Point

            hit = gdf[gdf.contains(Point(x, y))]
            if not len(hit):
                return None
            row = hit.iloc[0]
            return RegionalCandidate(name=str(row["name"]), source="otok", vrsta="otok",
                                     extent=row.geometry)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Island lookup failed: %s", exc)
            return None

    # (d) ─────────────────────────────────────────────────────────────
    def nearest_regional(self, x: float, y: float, *, limit: int = NEAREST_REGIONAL,
                         radius_m: float = REGIONAL_RADIUS_M) -> list[RegionalCandidate]:
        gdf = self._regional_points()
        if gdf is None:
            return []
        try:
            near = gdf.iloc[list(gdf.sindex.intersection(
                (x - radius_m, y - radius_m, x + radius_m, y + radius_m)))]
            found: dict[str, RegionalCandidate] = {}
            for _, row in near.iterrows():
                d = math.hypot(row.geometry.x - x, row.geometry.y - y)
                name = str(row.get("geografskoime") or "").strip()
                if not name or d > radius_m:
                    continue
                key = normalize_for_matching(name)
                if key in found and found[key].distance_m <= d:
                    continue
                found[key] = RegionalCandidate(
                    name=name, source="rgi-regionalno", vrsta=row.get("vrstaobiljezja"),
                    x=float(row.geometry.x), y=float(row.geometry.y), distance_m=d)
            return sorted(found.values(), key=lambda c: c.distance_m)[:limit]
        except Exception as exc:  # noqa: BLE001
            logger.warning("Regional point lookup failed: %s", exc)
            return []

    # (c) ─────────────────────────────────────────────────────────────
    def from_neighbours(self, x: float, y: float,
                        neighbours: list[tuple[float, float, str]],
                        *, radius_m: float = NEIGHBOUR_RADIUS_M) -> list[RegionalCandidate]:
        """Regional names in the Lokalitet of SB caves near (x, y).

        ``neighbours``: (x, y, Lokalitet) of SB caves (the cave itself may be
        among them — it is skipped by position)."""
        names = self._regional_names()
        if not names:
            return []
        near = [(nx, ny, lok) for nx, ny, lok in neighbours
                if 0.5 < math.hypot(nx - x, ny - y) <= radius_m]
        with_lok = [n for n in near if n[2] and str(n[2]).strip()]
        if not with_lok:
            return []
        counts: dict[str, int] = {}
        for _nx, _ny, lok in with_lok:
            seen: set[str] = set()
            for token in _tokens(str(lok)):
                match = fuzzy_best_match(token, names, score_cutoff=_TOKEN_CUTOFF)
                if match is not None and match[0] not in seen:
                    seen.add(match[0])
                    counts[match[0]] = counts.get(match[0], 0) + 1
        out = []
        for name, count in sorted(counts.items(), key=lambda kv: -kv[1]):
            point = self._regional_point(name, x, y)
            cand = RegionalCandidate(name=name, source="sb-susjedi",
                                     support=f"{count}/{len(with_lok)}")
            if point is not None:
                cand.vrsta, cand.x, cand.y = point
                cand.distance_m = math.hypot(cand.x - x, cand.y - y)
            out.append(cand)
        return out

    # ── internals ────────────────────────────────────────────────────
    def _load(self, attr: str, filename: str):
        cached = getattr(self, attr)
        if cached is not None:   # False = tried and failed (a frame has no truth value)
            return None if cached is False else cached
        setattr(self, attr, False)
        if self.data_dir is None or not (self.data_dir / filename).exists():
            return None
        try:
            import geopandas as gpd

            gdf = gpd.read_file(self.data_dir / filename)
            gdf.sindex  # noqa: B018
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not load %s: %s", filename, exc)
            return None
        setattr(self, attr, gdf)
        return gdf

    def _regional_points(self):
        if self._regional is not None:
            return None if self._regional is False else self._regional
        self._regional = False
        if self.data_dir is None:
            return None
        path = self.data_dir / "rgi_named_places.gpkg"
        if not path.exists():
            return None
        try:
            import geopandas as gpd

            quoted = ", ".join("'" + t.replace("'", "''") + "'" for t in REGIONAL_TYPE_NAMES)
            gdf = gpd.read_file(path, where=f"vrstaobiljezja IN ({quoted})")
            gdf.sindex  # noqa: B018
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not load regional RGI points: %s", exc)
            return None
        self._regional = gdf
        return gdf

    def _regional_names(self) -> list[str]:
        gdf = self._regional_points()
        if gdf is None:
            return []
        return sorted({str(n).strip() for n in gdf["geografskoime"].dropna() if str(n).strip()})

    def _regional_point(self, name: str, x: float, y: float):
        """(vrsta, x, y) of the nearest regional RGI point with this name."""
        gdf = self._regional_points()
        if gdf is None:
            return None
        rows = gdf[gdf["geografskoime"] == name]
        best = None
        for _, row in rows.iterrows():
            d = math.hypot(row.geometry.x - x, row.geometry.y - y)
            if best is None or d < best[0]:
                best = (d, row.get("vrstaobiljezja"), float(row.geometry.x), float(row.geometry.y))
        return best[1:] if best else None


def build_islands(data_dir: Path) -> int | None:
    """Write ``otoci.gpkg`` from naselja.gpkg + the RGI ``otok`` points;
    returns the island count, or None when the inputs are missing."""
    naselja = data_dir / "naselja.gpkg"
    rgi = data_dir / "rgi_named_places.gpkg"
    if not naselja.exists() or not rgi.exists():
        return None
    import geopandas as gpd
    from shapely.ops import unary_union

    polygons = gpd.read_file(naselja, columns=["NA_IME"]).to_crs("EPSG:3765")
    land = unary_union(polygons.geometry.buffer(_UNION_BUFFER_M).values)
    parts = gpd.GeoDataFrame(geometry=list(getattr(land, "geoms", [land])), crs="EPSG:3765")
    points = gpd.read_file(rgi, where="vrstaobiljezja = 'otok'").to_crs("EPSG:3765")
    joined = gpd.sjoin(points, parts, predicate="within")
    rows = []
    for index, group in joined.groupby("index_right"):
        names = sorted({str(n).strip() for n in group["geografskoime"] if str(n).strip()})
        if names:
            rows.append({"name": ", ".join(names),
                         "geometry": parts.geometry.iloc[index].simplify(_OUTLINE_SIMPLIFY_M)})
    islands = gpd.GeoDataFrame(rows, geometry="geometry", crs="EPSG:3765")
    islands.to_file(data_dir / ISLANDS_GPKG, driver="GPKG")
    return len(islands)


def _tokens(text: str) -> list[str]:
    import re

    return [p.strip() for p in re.split(r"[,;/]+", text) if p.strip()]
