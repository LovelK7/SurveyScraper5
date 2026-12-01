"""DMV hillshade for the 4G locality map (4G project 0001, T2).

A window around the entrance is cut from the offline EL-COV tiles (20 m
cells, EPSG:3045), mosaicked across tile seams, reprojected to Web Mercator
(EPSG:3857 — what the dashboard's Leaflet map and the DGU TK25 WMS tiles
use) at ~8 m/px with bilinear resampling to soften the 20 m steps, and
shaded there. Measured 2026-12-01: a 6 km window reads and shades in ~11 ms,
so it is made per cave on demand rather than as a whole-tile pyramid.

**Encoding: black with alpha.** ``alpha = 1 − shade / shade_flat`` — flat
ground is transparent, lit slopes too, shadowed ones darken. Compositing
black at alpha *a* equals a multiply blend by (1 − a), so the PNG darkens
TK25 like a GIS hillshade without CSS ``mix-blend-mode`` (which would not
blend across Leaflet's panes — each pane is its own stacking context).
Nodata (sea, holes) is alpha 0. The page's opacity slider scales it.

**One light, from the north-west** (315°, 45° up) — the cartographic
convention. A GDAL-style multidirectional shade (225–360°, sin²-weighted)
was tried first on SB 1220 over TK25 and read washed-out and swirly; the
single light made the dolines and ridges plain (2026-12-01).

The PNG is written with the standard library (zlib), so nothing beyond the
``[geo]`` extra is needed. Fail-soft: any problem → a note and ``None``.
"""

from __future__ import annotations

import logging
import math
import struct
import zlib
from pathlib import Path

logger = logging.getLogger(__name__)

# Ground half-width of the window around the entrance. ±4 km ended inside
# the visible map on a wide screen at the first view (SB 1220, 2026-12-01).
HALF_SIZE_M = 6_000.0
# Ground metres per output pixel; 2 px per DEM cell keeps the slopes smooth
# and the PNG at 1200 px.
RESOLUTION_M = 10.0
# Vertical exaggeration — a 20 m grid flattens karst microrelief.
Z_FACTOR = 1.5
ALTITUDE_DEG = 45.0
AZIMUTH_DEG = 315.0
# Pre-shade smoothing: three box passes of this radius (px) ≈ a Gaussian of
# σ ≈ 3.5 px ≈ 28 m. The DMV itself carries faint ~500 m block seams and
# triangle facets (seen in its raw 20 m grid, SB 1220, 2026-12-01) that a
# hillshade otherwise draws as a grid of lines and a crumpled texture.
SMOOTH_RADIUS_PX = 3
# Extra pixels around the grid so the gradient and the blur at the edge are
# defined (3 passes × radius, plus the gradient's own cell).
_PAD = 3 * SMOOTH_RADIUS_PX + 2
# Read margin around the window in the DEM's own CRS (metres).
_READ_MARGIN_M = 100.0


def render(elevation_finder, x_htrs: float, y_htrs: float, out_png: Path,
           notes: list[str]) -> dict | None:
    """Write the hillshade PNG; ``{"png", "bounds": [[s, w], [n, e]], ...}`` or None."""
    try:
        import numpy as np
        import rasterio
        from pyproj import Transformer
        from rasterio.transform import from_origin
        from rasterio.warp import Resampling, reproject, transform_bounds
        from rasterio.windows import from_bounds
    except ImportError as exc:
        notes.append(f"Sjenčanje reljefa nije moguće ({exc.name} nije instaliran, extra [geo]).")
        return None

    try:
        to_merc = Transformer.from_crs("EPSG:3765", "EPSG:3857", always_xy=True)
        to_wgs = Transformer.from_crs("EPSG:3765", "EPSG:4326", always_xy=True)
        cx, cy = to_merc.transform(x_htrs, y_htrs)
        _lon, lat = to_wgs.transform(x_htrs, y_htrs)
        scale = 1.0 / math.cos(math.radians(lat))  # 3857 units per ground metre
        res = RESOLUTION_M * scale
        size = int(math.ceil(2 * HALF_SIZE_M / RESOLUTION_M)) + 2 * _PAD
        left = cx - HALF_SIZE_M * scale - _PAD * res
        top = cy + HALF_SIZE_M * scale + _PAD * res
        dst_transform = from_origin(left, top, res, res)
        right, bottom = left + size * res, top - size * res

        min_e, min_n, max_e, max_n = transform_bounds("EPSG:3857", "EPSG:3045",
                                                      left, bottom, right, top, densify_pts=21)
        tiles = elevation_finder.tiles_for_bbox(
            min_e - _READ_MARGIN_M, min_n - _READ_MARGIN_M,
            max_e + _READ_MARGIN_M, max_n + _READ_MARGIN_M, notes)
        if not tiles:
            notes.append("Nema DMV pločice za okolicu ulaza – karta bez sjenčanja reljefa.")
            return None

        dem = np.full((size, size), np.nan, dtype="float32")
        for path in tiles:
            with rasterio.open(path) as src:
                window = from_bounds(min_e - _READ_MARGIN_M, min_n - _READ_MARGIN_M,
                                     max_e + _READ_MARGIN_M, max_n + _READ_MARGIN_M,
                                     src.transform)
                nodata = src.nodata if src.nodata is not None else -9999.0
                block = src.read(1, window=window, boundless=True,
                                 fill_value=nodata).astype("float32")
                block[(block == nodata) | (block < -500)] = np.nan
                part = np.full((size, size), np.nan, dtype="float32")
                reproject(block, part, src_transform=src.window_transform(window),
                          src_crs=src.crs, src_nodata=np.nan,
                          dst_transform=dst_transform, dst_crs="EPSG:3857",
                          dst_nodata=np.nan, resampling=Resampling.bilinear)
            # First valid value wins: seams and one tile's holes heal.
            dem = np.where(np.isnan(dem), part, dem)

        if np.isnan(dem).all():
            notes.append("DMV pločice ne sadrže podatke za okolicu ulaza – bez sjenčanja.")
            return None

        alpha = shade_alpha(smooth(dem, SMOOTH_RADIUS_PX), RESOLUTION_M)[_PAD:-_PAD, _PAD:-_PAD]
        out_png.parent.mkdir(parents=True, exist_ok=True)
        write_gray_alpha_png(out_png, alpha)

        inner_left, inner_top = left + _PAD * res, top - _PAD * res
        inner_right = inner_left + alpha.shape[1] * res
        inner_bottom = inner_top - alpha.shape[0] * res
        to_ll = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)
        west, south = to_ll.transform(inner_left, inner_bottom)
        east, north = to_ll.transform(inner_right, inner_top)
        return {
            "png": out_png.name,
            "bounds": [[round(south, 6), round(west, 6)], [round(north, 6), round(east, 6)]],
            "resolution_m": RESOLUTION_M,
            "tiles": [p.name for p in tiles],
        }
    except Exception as exc:  # noqa: BLE001 — fail-soft by contract
        logger.warning("Hillshade failed: %s", exc)
        notes.append(f"Sjenčanje reljefa nije uspjelo: {exc}")
        return None


def smooth(dem, radius: int):
    """NaN-aware approximate Gaussian: three separable box blurs, normalised
    by the blurred valid-mask so nodata neither spreads nor drags values;
    NaN cells stay NaN."""
    import numpy as np

    if radius <= 0:
        return dem
    valid = ~np.isnan(dem)
    values = np.where(valid, dem, 0.0).astype("float64")
    weights = valid.astype("float64")
    for _ in range(3):
        for axis in (0, 1):
            values = _box(values, radius, axis)
            weights = _box(weights, radius, axis)
    with np.errstate(invalid="ignore", divide="ignore"):
        out = values / weights
    out[~valid] = np.nan
    return out


def _box(array, radius: int, axis: int):
    """Mean over a (2r+1) window along one axis, edges clamped."""
    import numpy as np

    pad = [(0, 0), (0, 0)]
    pad[axis] = (radius + 1, radius)
    padded = np.pad(array, pad, mode="edge")
    csum = np.cumsum(padded, axis=axis)
    width = 2 * radius + 1
    upper = np.take(csum, range(width, csum.shape[axis]), axis=axis)
    lower = np.take(csum, range(0, csum.shape[axis] - width), axis=axis)
    return (upper - lower) / width


def shade_alpha(dem, ground_res_m: float):
    """uint8 alpha of the hillshade; NaN cells → 0.

    Rows run north → south, columns west → east; ``ground_res_m`` is the
    true ground spacing of the grid cells. Illumination is the dot product
    of the surface normal with the unit vector towards the light, in
    (east, north, up) — no aspect-angle conventions to get backwards.
    """
    import numpy as np

    d_row, d_col = np.gradient(dem.astype("float64"), ground_res_m)
    dz_east = d_col * Z_FACTOR
    dz_north = -d_row * Z_FACTOR
    norm = np.sqrt(dz_east ** 2 + dz_north ** 2 + 1.0)
    alt, az = math.radians(ALTITUDE_DEG), math.radians(AZIMUTH_DEG)
    shade = np.clip((-dz_east * math.sin(az) * math.cos(alt)
                     - dz_north * math.cos(az) * math.cos(alt)
                     + math.sin(alt)) / norm, 0.0, None)

    alpha = np.clip(1.0 - shade / math.sin(alt), 0.0, 1.0) * 255.0
    alpha = np.where(np.isnan(alpha), 0.0, alpha)
    return np.round(alpha).astype("uint8")


def write_gray_alpha_png(path: Path, alpha) -> None:
    """A black grey+alpha PNG (colour type 4) from a uint8 alpha array."""
    import numpy as np

    height, width = alpha.shape
    pixels = np.zeros((height, width, 2), dtype="uint8")
    pixels[..., 1] = alpha
    rows = np.hstack([np.zeros((height, 1), dtype="uint8"),
                      pixels.reshape(height, width * 2)])

    def chunk(kind: bytes, body: bytes) -> bytes:
        return (struct.pack(">I", len(body)) + kind + body
                + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", width, height, 8, 4, 0, 0, 0)
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(rows.tobytes(), 9)) + chunk(b"IEND", b""))
    path.write_bytes(data)
