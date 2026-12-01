"""geo/: the locality map's data (mapdata), scale tiers and hillshade.

No network and no real geodata: RGI / admin / elevation are stubs, the DEM
is a synthetic cone GeoTIFF in EPSG:3045 written to tmp. The one test that
reads the real RGI vocabulary skips when data/geo is not provisioned.
"""

from __future__ import annotations

import math
import zlib
from pathlib import Path

import pytest

from cave_dossier.geo import hillshade, mapdata
from cave_dossier.geo.locality import LocalityFinder, unsuitable_reason
from cave_dossier.geo.models import AdminPlacement, NamedPlaceHit
from cave_dossier.geo.rgi_client import RGIClient
from cave_dossier.geo.scale_tiers import LOKALNO, MIKRO, REGIONAL_TYPES, REGIONALNO, tier_of

# A real-looking HTRS96 point (Gorski kotar) so pyproj gives sane lat/lon.
X0, Y0 = 351_016.0, 5_032_974.0


# ── stubs ────────────────────────────────────────────────────────────
class StubRGI:
    def __init__(self, hits):
        self.hits = hits
        self.calls: list[float | None] = []
        self.used_offline_fallback = False

    def query_nearby(self, x, y, radius_m=None):
        self.calls.append(radius_m)
        found = [h for h in self.hits if radius_m is None or h.distance_m <= radius_m]
        return sorted(found, key=lambda h: h.distance_m)


class StubAdmin:
    def lookup(self, x, y):
        return AdminPlacement(naselje="Soboli", opcina="Čavle",
                              zupanija="Primorsko-goranska", source="shapefile")

    def nearby_naselje_names(self, x, y, radius_m):
        return ["Soboli"]


def hit(name, vrsta, dx, dy):
    return NamedPlaceHit(identifikator=name, geografskoime=name, vrstaobiljezja=vrsta,
                         distance_m=math.hypot(dx, dy), x=X0 + dx, y=Y0 + dy)


HITS = [
    hit("Vodeni dolac", "ponikva, vrtača, do, dolac, duliba, dumača, padež, vrtop", 0, 400),
    hit("Crni kuk", "vrh", 900, -900),
    hit("Daleki vrh", "vrh", 2500, 0),             # mikro beyond 2 km → dropped
    hit("Cajtige", "dio planine", -3000, 0),       # lokalno at 3 km → kept
    hit("Risnjak", "planina", 0, -4000),           # regionalno at 4 km → kept
    hit("Sv. Ivan", "kapela", 200, 0),             # unsuitable, near → shown, reason
    hit("Daleka kapela", "kapela", 3500, 0),       # unsuitable, far → dropped
]


def build(sb_lokalitet=None, hits=HITS):
    rgi = StubRGI(list(hits))
    cave = mapdata.CaveInputs(broj=1220, name="Hrđava špilja", x=X0, y=Y0,
                              sb_lokalitet=sb_lokalitet)
    data = mapdata.build_map_data(cave, rgi_client=rgi, admin_lookup=StubAdmin(),
                                  finder_radius_m=2000.0)
    return data, rgi


# ── scale tiers ──────────────────────────────────────────────────────
def test_tiers():
    assert tier_of("vrh") == MIKRO
    assert tier_of(None) == MIKRO
    assert tier_of("nepoznata vrsta") == MIKRO
    assert tier_of("dio planine") == LOKALNO
    assert tier_of("bjelogorična šuma") == MIKRO     # forests are stands, not regions
    assert tier_of("planina") == REGIONALNO
    assert tier_of("Polje u krsu") == REGIONALNO     # accent / case folded
    assert tier_of("polje") == LOKALNO               # whole-value match, not substring
    assert tier_of("dio gore") == LOKALNO and tier_of("gora") == REGIONALNO


def test_regional_types_exist_in_the_real_rgi_vocabulary():
    """A typo in REGIONAL_TYPES would silently demote a mountain to mikro."""
    gpkg = Path(__file__).resolve().parents[3] / "data" / "geo" / "rgi_named_places.gpkg"
    if not gpkg.exists():
        pytest.skip("data/geo not provisioned")
    gpd = pytest.importorskip("geopandas")
    from cave_dossier.geo.toponym_matcher import normalize_for_matching

    vocabulary = {normalize_for_matching(v) for v in
                  gpd.read_file(gpkg, columns=["vrstaobiljezja"], ignore_geometry=True)
                  ["vrstaobiljezja"].dropna().unique()}
    assert REGIONAL_TYPES <= vocabulary


def test_unsuitable_reasons():
    assert unsuitable_reason("vrh") is None
    assert "Najbliže mjesto" in unsuitable_reason("zaselak")
    assert unsuitable_reason("kapela") == "sakralni ili spomen objekt"
    assert unsuitable_reason("lokalna cesta") == "prometnica ili ugostiteljski objekt"


def test_bearing_labels():
    assert mapdata.bearing_label(0, 10) == "S"
    assert mapdata.bearing_label(10, 10) == "SI"
    assert mapdata.bearing_label(10, 0) == "I"
    assert mapdata.bearing_label(10, -10) == "JI"
    assert mapdata.bearing_label(0, -10) == "J"
    assert mapdata.bearing_label(-10, -10) == "JZ"
    assert mapdata.bearing_label(-10, 0) == "Z"
    assert mapdata.bearing_label(-10, 10) == "SZ"


# ── RGI keeps the point ──────────────────────────────────────────────
def test_rgi_parse_keeps_coordinates():
    client = RGIClient()
    data = {"features": [{"properties": {"identifikator": "1", "geografskoime": "Vrh",
                                         "vrstaobiljezja": "vrh"},
                          "geometry": {"coordinates": [100.0, 200.0]}}]}
    (only,) = client._parse_response(data, 100.0, 100.0)
    assert (only.x, only.y, only.distance_m) == (100.0, 200.0, 100.0)


def test_locate_with_given_hits_does_not_query():
    rgi = StubRGI(HITS)
    finding = LocalityFinder(rgi, StubAdmin()).locate(X0, Y0, hits=HITS[:2])
    assert rgi.calls == []
    assert finding.lokalitet == "Vodeni dolac"


# ── map data ─────────────────────────────────────────────────────────
def test_map_data_tiers_radii_and_auto():
    data, rgi = build()
    assert rgi.calls == [5000.0]                     # one wide query, nothing else
    names = [t["name"] for t in data["toponyms"]]
    assert names == ["Sv. Ivan", "Vodeni dolac", "Crni kuk", "Cajtige", "Risnjak"]
    by_name = {t["name"]: t for t in data["toponyms"]}
    assert by_name["Vodeni dolac"]["auto"] and by_name["Vodeni dolac"]["bearing"] == "S"
    assert by_name["Crni kuk"]["bearing"] == "JI" and by_name["Crni kuk"]["distance_m"] == 1273
    assert by_name["Cajtige"]["tier"] == LOKALNO
    assert by_name["Risnjak"]["tier"] == REGIONALNO
    assert not by_name["Sv. Ivan"]["eligible"] and by_name["Sv. Ivan"]["reason"]
    assert data["lokalitet"]["effective"] == ["Vodeni dolac"]
    assert data["lokalitet"]["source"] == "geo-rgi"
    assert data["admin"]["naselje"] == "Soboli"
    assert data["entrance"]["lat"] == pytest.approx(45.42, abs=0.01)
    assert by_name["Risnjak"]["lat"] < data["entrance"]["lat"]


def test_map_data_sb_lokalitet_wins_and_unmatched_tokens_are_kept():
    data, _ = build(sb_lokalitet="Risnjak, Gornji dolac")
    lok = data["lokalitet"]
    assert lok["effective"] == ["Risnjak", "Gornji dolac"] and lok["source"] == "sb"
    assert lok["auto"] == ["Vodeni dolac"]           # what the finder alone would pick
    assert lok["sb_unmatched"] == ["Gornji dolac"]
    assert {t["name"] for t in data["toponyms"] if t["sb_match"]} == {"Risnjak"}


def test_map_data_without_hits():
    data, _ = build(hits=[])
    assert data["toponyms"] == [] and data["lokalitet"]["effective"] == []
    assert data["lokalitet"]["source"] is None


def test_cache_freshness(tmp_path):
    class S:
        geo_data_dir = tmp_path
        geo_rgi_radius_m = 2000.0

    cave = mapdata.CaveInputs(broj=1, name="x", x=X0, y=Y0)
    inputs = mapdata.cache_inputs(cave, S)
    cached = {"inputs": inputs, "hillshade": {"png": "hillshade.png"}}
    assert mapdata.is_fresh(cached, inputs, offline=False)
    assert not mapdata.is_fresh({**cached, "hillshade": None}, inputs, offline=False)
    assert mapdata.is_fresh({**cached, "hillshade": None}, inputs, offline=True)
    moved = mapdata.cache_inputs(mapdata.CaveInputs(broj=1, name="x", x=X0 + 5, y=Y0), S)
    assert not mapdata.is_fresh(cached, moved, offline=False)
    assert not mapdata.is_fresh(None, inputs, offline=True)


# ── hillshade ────────────────────────────────────────────────────────
np = pytest.importorskip("numpy")


def cone(size=101, res=8.0):
    yy, xx = np.mgrid[0:size, 0:size]
    c = size // 2
    return (1000.0 - np.hypot(xx - c, yy - c) * res * 0.4).astype("float32")


def test_shade_alpha_lights_the_northwest_and_darkens_the_southeast():
    alpha = hillshade.shade_alpha(cone(), 8.0)
    c = 50
    assert alpha[c - 20, c - 20] == 0            # NW flank faces the light
    assert alpha[c + 20, c + 20] > 100           # SE flank in shadow
    flat = hillshade.shade_alpha(np.full((20, 20), 500.0, dtype="float32"), 8.0)
    assert flat.max() == 0                       # flat ground stays transparent


def test_smooth_keeps_nodata_and_flat_fields():
    dem = np.full((30, 30), 700.0)
    dem[10:12, 10:12] = np.nan
    out = hillshade.smooth(dem, 3)
    assert np.isnan(out[10, 10]) and not np.isnan(out[0, 0])
    assert np.allclose(out[~np.isnan(out)], 700.0)
    alpha = hillshade.shade_alpha(out, 8.0)
    assert alpha[10, 10] == 0


def test_png_is_valid_gray_alpha(tmp_path):
    alpha = np.arange(12, dtype="uint8").reshape(3, 4) * 20
    path = tmp_path / "a.png"
    hillshade.write_gray_alpha_png(path, alpha)
    raw = path.read_bytes()
    assert raw[:8] == b"\x89PNG\r\n\x1a\n" and raw[12:16] == b"IHDR"
    idat = raw[raw.index(b"IDAT") + 4:raw.index(b"IEND") - 8]
    rows = np.frombuffer(zlib.decompress(idat), dtype="uint8").reshape(3, 1 + 4 * 2)
    assert (rows[:, 0] == 0).all() and (rows[:, 2::2] == alpha).all() and (rows[:, 1::2] == 0).all()


def _write_cone_tiles(tmp_path, split: bool) -> list[Path]:
    rasterio = pytest.importorskip("rasterio")
    pyproj = pytest.importorskip("pyproj")
    from rasterio.transform import from_origin

    e0, n0 = pyproj.Transformer.from_crs("EPSG:3765", "EPSG:3045",
                                         always_xy=True).transform(X0, Y0)
    size, res = 800, 20.0
    left, top = e0 - size * res / 2, n0 + size * res / 2
    yy, xx = np.mgrid[0:size, 0:size]
    z = (1500.0 - np.hypot(xx - size / 2, yy - size / 2) * res * 0.1).astype("float32")
    parts = []
    if split:  # two overlapping tiles, each with nodata where the other has data
        west, east = z.copy(), z.copy()
        west[:, 420:] = -9999.0
        east[:, :380] = -9999.0
        parts = [west, east]
    else:
        parts = [z]
    paths = []
    for i, part in enumerate(parts):
        path = tmp_path / f"RH_ELEV_{i}.tif"
        with rasterio.open(path, "w", driver="GTiff", width=size, height=size, count=1,
                           dtype="float32", crs="EPSG:3045", nodata=-9999.0,
                           transform=from_origin(left, top, res, res)) as dst:
            dst.write(part, 1)
        paths.append(path)
    return paths


class StubElevation:
    def __init__(self, paths):
        self.paths = paths

    def tiles_for_bbox(self, *bbox_and_notes):
        return list(self.paths)


def test_render_bounds_contain_the_entrance_and_seams_heal(tmp_path):
    pyproj = pytest.importorskip("pyproj")
    from PIL import Image

    lon, lat = pyproj.Transformer.from_crs("EPSG:3765", "EPSG:4326",
                                           always_xy=True).transform(X0, Y0)
    alphas = {}
    for split in (False, True):
        folder = tmp_path / str(split)
        folder.mkdir()
        notes: list[str] = []
        out = folder / "hs.png"
        result = hillshade.render(StubElevation(_write_cone_tiles(folder, split)),
                                  X0, Y0, out, notes)
        assert result is not None, notes
        (south, west), (north, east) = result["bounds"]
        assert south < lat < north and west < lon < east
        side = 2 * hillshade.HALF_SIZE_M
        assert north - south == pytest.approx(side / 111_200, rel=0.05)
        alphas[split] = np.array(Image.open(out).convert("LA"))[..., 1].astype(int)
    pixels = round(2 * hillshade.HALF_SIZE_M / hillshade.RESOLUTION_M)
    assert alphas[True].shape == (pixels, pixels)
    # The seam mosaic matches the single tile (nothing lost at the join).
    assert np.abs(alphas[True] - alphas[False]).max() <= 2


def test_render_without_tiles_is_a_note(tmp_path):
    notes: list[str] = []
    assert hillshade.render(StubElevation([]), X0, Y0, tmp_path / "x.png", notes) is None
    assert any("DMV" in n for n in notes)


# ── the operator's choice (lokalitet-objekt.json) ────────────────────
def test_choice_round_trip_and_tolerance(tmp_path):
    from cave_dossier.geo.locality_choice import CHOICE_FILE, read_choice, write_choice

    assert read_choice(None) is None and read_choice(tmp_path) is None
    write_choice(tmp_path, ["Vodeni dolac", " Crni  kuk ", "vodeni DOLAC", "Risnjak"], x=X0, y=Y0)
    choice = read_choice(tmp_path)
    assert choice.names == ["Vodeni dolac", "Crni kuk", "Risnjak"]
    assert choice.text == "Vodeni dolac, Crni kuk, Risnjak" and choice.saved
    assert not choice.moved_from(X0 + 3, Y0) and choice.moved_from(X0 + 50, Y0)
    path = tmp_path / CHOICE_FILE
    # Hand-edited: a BOM, the list turned into one string, numbers as text.
    path.write_text('\ufeff{"lokalitet": "Dolac; Velebit", "point": {"x": "351016,0", "y": null}}',
                    encoding="utf-8")
    choice = read_choice(tmp_path)
    assert choice.names == ["Dolac", "Velebit"] and choice.x == 351016.0 and choice.y is None
    assert not choice.moved_from(0, 0)          # no full point → no warning
    notes: list[str] = []
    path.write_text("{nije json", encoding="utf-8")
    assert read_choice(tmp_path, notes) is None and notes
    path.write_text('{"lokalitet": []}', encoding="utf-8")
    assert read_choice(tmp_path) is None
    write_choice(tmp_path, [])                  # an empty choice deletes the file
    assert not path.exists()


def test_map_data_operator_choice_wins():
    from cave_dossier.geo.locality_choice import LocalityChoice

    rgi = StubRGI(list(HITS))
    cave = mapdata.CaveInputs(broj=1220, name="x", x=X0, y=Y0, sb_lokalitet="Risnjak")
    choice = LocalityChoice(names=["Crni kuk", "Risnjak"], x=X0 + 100, y=Y0)
    data = mapdata.build_map_data(cave, rgi_client=rgi, admin_lookup=StubAdmin(),
                                  finder_radius_m=2000.0, choice=choice)
    lok = data["lokalitet"]
    assert lok["effective"] == ["Crni kuk", "Risnjak"] and lok["source"] == "operator"
    assert {t["name"] for t in data["toponyms"] if t["chosen"]} == {"Crni kuk", "Risnjak"}
    assert any("drugu točku" in n for n in data["notes"])


# ── regional names (T11) ─────────────────────────────────────────────
def _regional_data(tmp_path):
    """naselja: two naselja on one island (touching), one on the mainland;
    RGI: an 'otok' point on the island, a 'planina' point, a 'vrh'."""
    gpd = pytest.importorskip("geopandas")
    from shapely.geometry import Point, box

    island_a = box(X0 - 3000, Y0 - 2000, X0, Y0 + 2000)
    island_b = box(X0, Y0 - 2000, X0 + 3000, Y0 + 2000)          # shares an edge with a
    mainland = box(X0 + 10_000, Y0 - 5000, X0 + 20_000, Y0 + 5000)
    gpd.GeoDataFrame({"NA_IME": ["A", "B", "Kopno"]}, geometry=[island_a, island_b, mainland],
                     crs="EPSG:3765").to_file(tmp_path / "naselja.gpkg", driver="GPKG")
    gpd.GeoDataFrame(
        {"identifikator": ["1", "2", "3"], "geografskoime": ["Testotok", "Velebit", "Vrh"],
         "vrstaobiljezja": ["otok", "planina", "vrh"]},
        geometry=[Point(X0 + 500, Y0), Point(X0 + 15_000, Y0 + 20_000), Point(X0, Y0 + 100)],
        crs="EPSG:3765").to_file(tmp_path / "rgi_named_places.gpkg", driver="GPKG")


def test_islands_and_regional_lookup(tmp_path):
    from cave_dossier.geo.regional import RegionalLookup, build_islands

    _regional_data(tmp_path)
    assert build_islands(tmp_path) == 1                # the two naselja merge into one island
    look = RegionalLookup(tmp_path)
    island = look.island(X0 - 2500, Y0 + 1500)
    assert island.name == "Testotok" and island.extent_backed
    assert look.island(X0 + 15_000, Y0) is None        # mainland: no otok inside
    assert look.island(X0 - 2500, Y0) is not None      # asked twice: the cache answers
    near = look.nearest_regional(X0, Y0)
    assert [c.name for c in near] == ["Testotok", "Velebit"]   # 'vrh' is not regional
    assert near[1].distance_m == pytest.approx(math.hypot(15_000, 20_000))
    neighbours = [(X0, Y0, "Velebit"),                  # the cave itself: skipped
                  (X0 + 500, Y0, "Velebit, Dolac"), (X0 - 800, Y0, "Velebiti"),
                  (X0 + 900, Y0, "Dolac"), (X0 + 9000, Y0, "Velebit")]   # too far
    (velebit,) = look.from_neighbours(X0, Y0, neighbours)
    assert velebit.name == "Velebit" and velebit.support == "2/3"
    assert velebit.source == "sb-susjedi" and not velebit.extent_backed
    assert RegionalLookup(tmp_path / "nema").island(X0, Y0) is None   # fail-soft


def test_auto_lokalitet_appends_only_an_extent_backed_island(tmp_path):
    from cave_dossier.geo.locality import auto_lokalitet_names
    from cave_dossier.geo.regional import RegionalLookup, build_islands

    assert auto_lokalitet_names(HITS[:2], None) == ["Vodeni dolac"]
    assert auto_lokalitet_names(HITS[:2], "Krk") == ["Vodeni dolac", "Krk"]
    assert auto_lokalitet_names([], "Krk") == ["Krk"]
    assert auto_lokalitet_names([hit("Krk", "otok", 0, 300)], "krk") == ["Krk"]   # no repeat
    _regional_data(tmp_path)
    build_islands(tmp_path)
    finder = LocalityFinder(StubRGI(HITS), StubAdmin(), RegionalLookup(tmp_path))
    assert finder.locate(X0 - 2500, Y0 + 1500, hits=HITS[:2]).lokalitet == "Vodeni dolac, Testotok"
    # SB wins: an SB Lokalitet is kept as it is, nothing appended.
    assert finder.locate(X0 - 2500, Y0 + 1500, sb_lokalitet="Neki dolac", hits=HITS[:2]).lokalitet == "Neki dolac"


def test_map_data_merges_regional_rows(tmp_path):
    from cave_dossier.geo.regional import RegionalLookup, build_islands

    _regional_data(tmp_path)
    build_islands(tmp_path)
    rgi = StubRGI([hit("Vodeni dolac", "vrh", 0, 400), hit("Testotok", "otok", 500, 0)])
    cave = mapdata.CaveInputs(broj=1, name="x", x=X0 - 2500, y=Y0 + 1500)
    data = mapdata.build_map_data(cave, rgi_client=rgi, admin_lookup=StubAdmin(),
                                  finder_radius_m=2000.0, regional_lookup=RegionalLookup(tmp_path),
                                  neighbours=[(X0 - 2000, Y0 + 1500, "Velebit")])
    regional = [t for t in data["toponyms"] if t["tier"] == 3]
    assert [(t["name"], t["source"]) for t in regional] == [
        ("Testotok", "otok"), ("Velebit", "sb-susjedi")]          # one row per name, best source first
    testotok = regional[0]
    assert testotok["auto"] and testotok["extent"]["type"] in ("Polygon", "MultiPolygon")
    assert regional[1]["support"] == "1/1"
    assert data["lokalitet"]["effective"] == ["Vodeni dolac", "Testotok"]   # small -> regional (D3, D8)
    assert data["lokalitet"]["source"] == "geo-rgi"


def test_generic_labels_and_settlement_parts_are_unsuitable():
    """T9 sweep (2026-12-01): RGI's 'Jama'/'Spilja'/'Škola' typed 'ostalo' are
    TK25 labels, not names; 'dio gradskog naselja' and plain 'selo' are
    settlements. None of them may become the automatic Lokalitet."""
    from cave_dossier.geo.locality import pick_auto_lokalitet

    assert unsuitable_reason("ostalo", "Jama") == "opća oznaka s karte, nije ime"
    assert unsuitable_reason("jama", "Jama") == "opća oznaka s karte, nije ime"
    assert unsuitable_reason(None, "Škola")
    assert unsuitable_reason("brdo", "Pećina") is None          # a hill called Pećina is a name
    assert unsuitable_reason("ostalo", "Jama pod Kukom") is None  # a real name, not the label
    assert "Najbliže mjesto" in unsuitable_reason("dio gradskog naselja, gradska četvrt")
    assert "Najbliže mjesto" in unsuitable_reason("selo")
    assert unsuitable_reason("polje") is None                    # whole-value 'selo' only
    hits = [hit("Jama", "ostalo", 0, 8), hit("Kolavići", "dio gradskog naselja, gradska četvrt", 0, 300),
            hit("Crni kuk", "vrh", 0, 500)]
    assert pick_auto_lokalitet(sorted(hits, key=lambda h: h.distance_m)).geografskoime == "Crni kuk"


def test_buildings_are_unsuitable_but_islets_are_not():
    assert unsuitable_reason("škola") == "građevina ili infrastruktura"
    assert unsuitable_reason("kamenolom") == "građevina ili infrastruktura"
    assert unsuitable_reason("planinarski dom, planinarska kuća, sklonište")
    assert unsuitable_reason("pošta")
    assert unsuitable_reason("otočić, školj, škoj, školjić, škojić") is None
    assert unsuitable_reason("pastirska kuća, katun, stan, torovi, zagradi, busača, pojata, pusta, struga") is None
    assert unsuitable_reason("arheološko nalazište, ruševina, iskopina") is None   # gradine stay


# ── protected areas (T11 b) ──────────────────────────────────────────
def test_area_names_read_like_croatian():
    from cave_dossier.geo.regional import area_name

    assert area_name("RISNJAK") == "Risnjak"
    assert area_name("ZAGORSKE GORE") == "Zagorske gore"
    assert area_name("ŽUMBERAK - SAMOBORSKO GORJE") == "Žumberak – Samoborsko gorje"   # en dash
    assert area_name("KANJON CETINE") == "Kanjon Cetine"
    assert area_name("", "Planina Biokovo") == "Planina Biokovo"


def test_protected_areas_join_the_automatic_lokalitet(tmp_path):
    gpd = pytest.importorskip("geopandas")
    from shapely.geometry import box
    from cave_dossier.geo.locality import auto_lokalitet_names
    from cave_dossier.geo.regional import PROTECTED_GPKG, RegionalLookup, build_islands

    _regional_data(tmp_path)
    build_islands(tmp_path)
    big = box(X0 - 50_000, Y0 - 50_000, X0 + 50_000, Y0 + 50_000)
    small = box(X0 - 3500, Y0 - 3000, X0 - 1000, Y0 + 3000)
    gpd.GeoDataFrame({"name": ["Velebit", "Sjeverni Velebit"], "kategorija": ["Park prirode", "Nacionalni park"],
                      "naziv_akt": ["", ""], "area": [big.area, small.area]},
                     geometry=[big, small], crs="EPSG:3765").to_file(tmp_path / PROTECTED_GPKG, driver="GPKG")
    look = RegionalLookup(tmp_path)
    areas = look.protected_areas(X0 - 2500, Y0 + 1500)
    assert [a.name for a in areas] == ["Sjeverni Velebit", "Velebit"]       # smallest first
    assert all(a.extent_backed and a.vrsta == a.vrsta.lower() for a in areas)
    # RGI's own spelling wins: the regional point is called "Velebit" there too.
    assert look.extent_names(X0 - 2500, Y0 + 1500) == ["Testotok", "Sjeverni Velebit", "Velebit"]
    assert look.extent_names(X0 + 15_000, Y0) == ["Velebit"]                # mainland, in the big park
    assert auto_lokalitet_names(HITS[:2], look.extent_names(X0 + 15_000, Y0)) == ["Vodeni dolac", "Velebit"]


def test_neighbour_names_far_away_are_ignored(tmp_path):
    from cave_dossier.geo.regional import RegionalLookup

    _regional_data(tmp_path)              # 'Velebit' point is 25 km off: kept
    look = RegionalLookup(tmp_path)
    assert [c.name for c in look.from_neighbours(X0, Y0, [(X0 + 500, Y0, "Velebit")])] == ["Velebit"]
    far = look.from_neighbours(X0 + 100_000, Y0, [(X0 + 100_500, Y0, "Velebit")])
    assert far == []                      # its only 'Velebit' point is ~100 km away
