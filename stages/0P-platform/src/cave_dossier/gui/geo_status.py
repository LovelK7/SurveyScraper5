"""The 4G panel's chips: is the one-time geo data on this computer?

Stdlib only, like the rest of the dashboard server (design-decisions
2026-09-24): file existence under ``geo.data_dir`` and ``find_spec`` for the
``[geo]`` extra — nothing heavy is imported, so the answer is instant and
never fails. What ``cavedossier geo fetch-data`` provisions is exactly what
is checked here (4G project 0001, T3).
"""

from __future__ import annotations

from importlib.util import find_spec
from pathlib import Path

GEO_MODULES = ("geopandas", "shapely", "pyproj", "rasterio")
ADMIN_FILES = ("naselja.gpkg", "jls.gpkg", "zupanije.gpkg")
RGI_FILE = "rgi_named_places.gpkg"
DEM_INDEX = "el_cov_index.gml"


def status(data_dir: Path | None) -> dict:
    """``{"extra", "admin", "rgi", "dem", "dem_tiles"}`` — see the 4G panel's
    chip table in app.js for what each state shows."""
    extra = "ok" if all(_has(m) for m in GEO_MODULES) else "missing"
    if data_dir is None:
        return {"extra": extra, "admin": "missing", "rgi": "missing",
                "dem": "no-index", "dem_tiles": 0}
    data_dir = Path(data_dir)
    tiles = sorted((data_dir / "dem").glob("RH_ELEV_*.tif")) if (data_dir / "dem").is_dir() else []
    if not (data_dir / DEM_INDEX).is_file():
        dem = "no-index"
    else:
        dem = "ok" if tiles else "none"
    return {
        "extra": extra,
        "admin": "ok" if all((data_dir / f).is_file() for f in ADMIN_FILES) else "missing",
        "rgi": "ok" if (data_dir / RGI_FILE).is_file() else "missing",
        "dem": dem,
        "dem_tiles": len(tiles),
    }


def _has(module: str) -> bool:
    try:
        return find_spec(module) is not None
    except (ImportError, ValueError):
        return False
