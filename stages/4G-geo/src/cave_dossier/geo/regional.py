"""Regional names for Lokalitet (4G project 0001, T11).

RGI gives every name as one point with no extent, so "Velebit" cannot be
found by distance (scale_tiers.py). Regional candidates come from elsewhere,
most certain first (user decisions 2026-12-01):

a. **The island the cave is on** — extent-backed. ``otoci.gpkg`` holds the
   land masses of the DGU naselja polygons (they follow the coastline:
   Krk's comes out at 406.7 km², the real island ~405) that contain an RGI
   ``otok`` point, named by it. Built once by ``geo fetch-data``.
b. **A protected area containing the cave** — extent-backed. National,
   nature and regional parks and značajni krajobrazi from the Bioportal WFS
   (``dzzpnpis:zasticeno_podrucje_poligoni``, EPSG:3765, "Javno dostupno";
   user's OK 2026-12-01), saved as ``zasticena_podrucja.gpkg`` by
   ``geo fetch-data``. The name is the area's short ``naziv`` ("RISNJAK"),
   spelled as RGI spells it when RGI knows it ("Risnjak").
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
PROTECTED_GPKG = "zasticena_podrucja.gpkg"
PROTECTED_WFS = "https://services.bioportal.hr/wfs"
PROTECTED_LAYER = "dzzpnpis:zasticeno_podrucje_poligoni"
# Categories that name a region a cave can be "in". Spomenici, park-šume,
# rezervati and the like are points of interest, not regions.
PROTECTED_CATEGORIES = ("Nacionalni park", "Park prirode", "Regionalni park", "Značajni krajobraz")
# Lower-cased inside a name built from the WFS's upper-case `naziv`
# ("KANJON CETINE" -> "Kanjon Cetine", "ZAGORSKE GORE" -> "Zagorske gore").
_COMMON_WORDS = frozenset({"gora", "gore", "gorje", "jezero", "jezera", "polje", "otočje", "rit",
                           "kanjon", "šuma", "dolina", "draga", "vrela", "vrelo", "izvor",
                           "rijeke", "rijeka", "otok", "otoka", "i", "s", "sa", "u", "na",
                           "dio", "zaljev", "uvala", "park", "slap", "slapovi", "spilja", "jama"})
NEIGHBOUR_RADIUS_M = 3_000.0
# A neighbour's token counts only for a regional name whose RGI label point
# lies within this: half of Velebit's ~145 km. Without it a neighbour's
# "Zvirinac"-like token matched the island Zverinac 143 km off (SB 1416).
NEIGHBOUR_NAME_MAX_M = 75_000.0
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
        return self.source in ("otok", "zasticeno-podrucje")


class RegionalLookup:
    """Lazy, fail-soft access to the island polygons and regional RGI points."""

    def __init__(self, data_dir: Path | None) -> None:
        self.data_dir = Path(data_dir) if data_dir is not None else None
        self._islands = None
        self._protected = None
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

    # (b) ─────────────────────────────────────────────────────────────
    def protected_areas(self, x: float, y: float) -> list[RegionalCandidate]:
        """Every regional protected area containing the point, smallest
        first (small -> regional, D3): NP Sjeverni Velebit before PP Velebit."""
        gdf = self._load("_protected", PROTECTED_GPKG)
        if gdf is None:
            return []
        try:
            from shapely.geometry import Point

            hit = gdf[gdf.contains(Point(x, y))]
            out = []
            for _, row in hit.sort_values("area").iterrows():
                out.append(RegionalCandidate(
                    name=self._rgi_spelling(str(row["name"])), source="zasticeno-podrucje",
                    vrsta=str(row["kategorija"]).lower(), extent=row.geometry))
            return out
        except Exception as exc:  # noqa: BLE001
            logger.warning("Protected-area lookup failed: %s", exc)
            return []

    def extent_names(self, x: float, y: float) -> list[str]:
        """The extent-backed regional names for the automatic Lokalitet (D8):
        the island, then the protected areas, smallest first."""
        names: list[str] = []
        island = self.island(x, y)
        if island is not None:
            names.append(island.name)
        for area in self.protected_areas(x, y):
            if all(normalize_for_matching(area.name) != normalize_for_matching(n) for n in names):
                names.append(area.name)
        return names

    def _rgi_spelling(self, name: str) -> str:
        names = self._regional_names()
        match = fuzzy_best_match(name, names, score_cutoff=_TOKEN_CUTOFF) if names else None
        return match[0] if match is not None else name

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
                if cand.distance_m > NEIGHBOUR_NAME_MAX_M:
                    continue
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


def fetch_protected_areas(data_dir: Path, timeout_s: float = 120.0) -> int | None:
    """Write ``zasticena_podrucja.gpkg`` from the Bioportal WFS (the regional
    categories only, active and public); the count, or None on failure."""
    import geopandas as gpd
    import requests

    params = {"service": "WFS", "version": "2.0.0", "request": "GetFeature",
              "typeNames": PROTECTED_LAYER, "outputFormat": "application/json",
              "propertyName": "naziv,naziv_akt,kategorija_zastite,status_zp,javni_podatak,povrsina,geom"}
    try:
        resp = requests.get(PROTECTED_WFS, params=params, timeout=timeout_s)
        resp.raise_for_status()
        features = resp.json().get("features") or []
    except (requests.RequestException, ValueError) as exc:
        logger.warning("Protected-area WFS failed: %s", exc)
        return None
    if not features:
        return None
    gdf = gpd.GeoDataFrame.from_features(features, crs="EPSG:3765")
    keep = (gdf["kategorija_zastite"].isin(PROTECTED_CATEGORIES)
            & (gdf["status_zp"].fillna(1) == 1) & (gdf["javni_podatak"].fillna(1) == 1))
    gdf = gdf[keep & gdf.geometry.notna()].copy()
    gdf["name"] = [area_name(n, a) for n, a in zip(gdf["naziv"], gdf["naziv_akt"])]
    gdf["kategorija"] = gdf["kategorija_zastite"]
    gdf["area"] = gdf.geometry.area
    gdf["geometry"] = gdf.geometry.buffer(0).simplify(_OUTLINE_SIMPLIFY_M)
    gdf = gdf[["name", "kategorija", "naziv_akt", "area", "geometry"]]
    gdf.to_file(data_dir / PROTECTED_GPKG, driver="GPKG")
    return len(gdf)


def area_name(naziv, naziv_akt=None) -> str:
    """A protected area's short name in normal case: the WFS's upper-case
    ``naziv`` ("ZAGORSKE GORE" -> "Zagorske gore"); its act name as fallback."""
    raw = str(naziv or "").strip() or str(naziv_akt or "").strip()
    words = raw.replace("–", "-").split()
    out = []
    for i, word in enumerate(words):
        low = word.lower()
        out.append(low if i and low in _COMMON_WORDS else low[:1].upper() + low[1:])
    # Croatian text takes the en dash between spaced words ("Mura – Drava").
    return " ".join(out).replace(" - ", " – ")


def _tokens(text: str) -> list[str]:
    import re

    return [p.strip() for p in re.split(r"[,;/]+", text) if p.strip()]
