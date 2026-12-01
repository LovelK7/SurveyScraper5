#!/usr/bin/env python3
"""Magnetic declination for a survey: draw the nacrt in geographic north (project 0008).

TopoDroid never sets a declination and cSurvey is told not to correct, so every
nacrt is drawn in magnetic north. This tool switches a cSurvey file to cSurvey's
own per-session correction (`nordcorrectionmode="1"`, `<session declinationenabled="1"
declination="X">`) and recalculates headlessly: the raw azimuths are never
touched, Therion applies the declination, and warping carries the bound sketch
onto the rotated centerline (T1 spike, brief §6a). `off` puts it back.

    python declination.py show  FILE | INTAKE --sb N  [--json]
    python declination.py apply FILE | INTAKE --sb N  [--date DD.MM.YYYY] [--value DEG]
                                [--htrs X Y | --latlon LAT LON] [--no-recalc]
    python declination.py off   FILE | INTAKE --sb N  [--no-recalc]

The value comes from the World Magnetic Model (WMM 2010–2025 bundled with
`pygeomag`, offline) for the entrance coordinates and each session's own date.
`--value` overrides it. Without flags, `apply` reads the cave's setting file
`deklinacija-objekt.json` (the dashboard's 3N › Deklinacija page writes it; it
sits in the SB_<broj>_... leaf or the Gost project folder):

    {"enabled": true, "date": null, "coords": {"src": "SB", "x": 345000, "y": 5010000},
     "value": 3.35, "model": "WMM2015", "computed": "2026-12-01"}

`date` null = each session's own date; a date overrides them all (the operator
corrected it). Coordinates are HTRS96/TM (EPSG:3765) x/y, or lat/lon; none at
all falls back to `declination.default_point` in tdx-mapping.json (the centre
of Croatia) with a note.

Refused, file untouched: a GPS-enabled survey (Therion would add its own
declination and grid convergence), a shot whose session is missing, a session
without a usable date, a date outside the model (2010-01-01 .. 2029-12-31) or in
the future.

Also used by KORAK 2 (`apply_step`, last step of fix_imported_linetypes.py) and
KORAK 3a (`north_label`, `geometry_problem`, nacrt_finish.py).

Stdlib only, plus `pygeomag` (lazy, optional: without it only `--value` works).
Free of repo imports, like its siblings: it travels in the operator kit.
"""

import argparse
import datetime
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
SETTING_NAME = "deklinacija-objekt.json"
DEFAULT_MAP = os.path.join(HERE, "tdx-mapping.json")
DATA_ENTRY = "_data.xml"

# The WMM releases pygeomag 1.1.0 bundles, each valid for five years. 2015v2 is
# the out-of-cycle 2019 revision of WMM2015 and supersedes it.
MODELS = ((2010, "WMM_2010.COF", "WMM2010"),
          (2015, "WMM_2015v2.COF", "WMM2015v2"),
          (2020, "WMM_2020.COF", "WMM2020"),
          (2025, "WMM_2025.COF", "WMM2025"))
MODEL_FIRST = datetime.date(2010, 1, 1)
MODEL_LAST = datetime.date(2029, 12, 31)

FALLBACK_DEFAULTS = {"enabled_by_default": False,
                     "default_point": {"lat": 45.1, "lon": 15.2},
                     "round": 2}

# A recalculated shot's direction (`<data b>`) differs from azimuth + declination
# only by loop-closure adjustment; on the T1 cave that was <= 0.10 deg, a file
# that was never recalculated was off by the whole declination.
GUARD_TOLERANCE_DEG = 0.5
GUARD_MIN_SHOT_M = 2.0

EN_DASH = "–"


class DeclinationError(ValueError):
    """The file cannot be corrected as asked; the message is for the operator."""


# ---------------------------------------------------------------------------
# dates

_ISO = re.compile(r"^\s*(\d{4})[-./](\d{1,2})[-./](\d{1,2})")
_HR = re.compile(r"^\s*(\d{1,2})\s*[./-]\s*(\d{1,2})\s*[./-]\s*(\d{4})")


def parse_date(text):
    """A date from what a survey or an operator writes, or None.

    TopoDroid writes `2025.06.18`, cSurvey `2025-06-18T00:00:00.0000000`,
    Excel/Word and people `18.6.2025.`.
    """
    if isinstance(text, datetime.datetime):
        return text.date()
    if isinstance(text, datetime.date):
        return text
    if not text or not isinstance(text, str):
        return None
    m = _ISO.match(text)
    if m:
        y, mo, d = (int(g) for g in m.groups())
    else:
        m = _HR.match(text)
        if not m:
            return None
        d, mo, y = (int(g) for g in m.groups())
    try:
        return datetime.date(y, mo, d)
    except ValueError:
        return None


def hr_date(d):
    """A date as Croatian operators write it: DD.MM.YYYY (user, 2026-12-01)."""
    if isinstance(d, str):
        d = parse_date(d)
    return d.strftime("%d.%m.%Y") if d else "-"


def date_problem(d, today=None):
    """Why `d` cannot be used (D4), or None."""
    today = today or datetime.date.today()
    if d is None:
        return "datum nedostaje ili nije citljiv"
    if d > today:
        return "datum %s je u buducnosti" % hr_date(d)
    if d < MODEL_FIRST:
        return "datum %s je prije 2010. (model WMM pokriva 2010%s2029)" % (hr_date(d), EN_DASH)
    if d > MODEL_LAST:
        return "datum %s je nakon 2029. (treba noviji pygeomag)" % hr_date(d)
    return None


def decimal_year(d):
    start = datetime.date(d.year, 1, 1)
    days = (datetime.date(d.year + 1, 1, 1) - start).days
    return d.year + (d - start).days / float(days)


# ---------------------------------------------------------------------------
# coordinates

# HTRS96/TM (EPSG:3765): transverse Mercator on GRS80, central meridian 16.5 E,
# scale 0.9999, false easting 500 km. The inverse series below (Snyder 1987,
# eq. 8-18..8-25) is good to millimetres here; a declination needs kilometres.
_A = 6378137.0
_F = 1 / 298.257222101
_K0 = 0.9999
_LON0 = 16.5
_FE = 500000.0


def htrs_to_wgs84(x, y):
    """(lat, lon) in degrees from HTRS96/TM coordinates.

    Croatian registers write the pair either way round (geodetic X = northing,
    or X = easting), so the value in the millions is taken as the northing.
    """
    x, y = float(x), float(y)
    easting, northing = (x, y) if y > x else (y, x)
    e2 = _F * (2 - _F)
    ep2 = e2 / (1 - e2)
    mu = northing / _K0 / (_A * (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256))
    e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    phi1 = (mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * math.sin(2 * mu)
            + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * math.sin(4 * mu)
            + (151 * e1 ** 3 / 96) * math.sin(6 * mu)
            + (1097 * e1 ** 4 / 512) * math.sin(8 * mu))
    s, c, t = math.sin(phi1), math.cos(phi1), math.tan(phi1)
    c1 = ep2 * c * c
    t1 = t * t
    n1 = _A / math.sqrt(1 - e2 * s * s)
    r1 = _A * (1 - e2) / (1 - e2 * s * s) ** 1.5
    d = (easting - _FE) / (n1 * _K0)
    lat = phi1 - (n1 * t / r1) * (d ** 2 / 2
                                  - (5 + 3 * t1 + 10 * c1 - 4 * c1 ** 2 - 9 * ep2) * d ** 4 / 24
                                  + (61 + 90 * t1 + 298 * c1 + 45 * t1 ** 2 - 252 * ep2
                                     - 3 * c1 ** 2) * d ** 6 / 720)
    lon = (d - (1 + 2 * t1 + c1) * d ** 3 / 6
           + (5 - 2 * c1 + 28 * t1 - 3 * c1 ** 2 + 8 * ep2 + 24 * t1 ** 2) * d ** 5 / 120) / c
    return math.degrees(lat), _LON0 + math.degrees(lon)


def _number(v):
    """A float from JSON/Excel/Word input ('5 012 345,6' included), or None."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        t = v.strip().replace(" ", "").replace(" ", "")
        if t.count(",") == 1 and t.count(".") == 0:
            t = t.replace(",", ".")
        try:
            return float(t)
        except ValueError:
            return None
    return None


def coords_from(spec):
    """(lat, lon, description) from a setting's `coords`, or None."""
    if not isinstance(spec, dict):
        return None
    src = spec.get("src") or "rucno"
    lat, lon = _number(spec.get("lat")), _number(spec.get("lon"))
    if lat is not None and lon is not None and -90 <= lat <= 90 and -180 <= lon <= 180:
        return lat, lon, "%s (%.4f, %.4f)" % (src, lat, lon)
    x, y = _number(spec.get("x")), _number(spec.get("y"))
    if x and y and min(x, y) > 100000 and max(x, y) > 4000000:
        lat, lon = htrs_to_wgs84(x, y)
        return lat, lon, "%s HTRS96 %.0f / %.0f" % (src, x, y)
    return None


# ---------------------------------------------------------------------------
# the model

def defaults(map_file=DEFAULT_MAP):
    out = dict(FALLBACK_DEFAULTS)
    try:
        with open(map_file, encoding="utf-8") as f:
            block = json.load(f).get("declination") or {}
        out.update({k: v for k, v in block.items() if not k.startswith("_")})
    except (OSError, ValueError):
        pass
    return out


def model_for(d):
    chosen = None
    for first_year, coefficients, name in MODELS:
        if d.year >= first_year:
            chosen = (coefficients, name)
    return chosen


def compute(lat, lon, d, ndigits=2):
    """(declination in degrees, east positive, model name) for a place and day.

    Raises DeclinationError when pygeomag is missing or the date is unusable.
    """
    problem = date_problem(d)
    if problem:
        raise DeclinationError(problem)
    try:
        from pygeomag import GeoMag
    except ImportError:
        raise DeclinationError("pygeomag nije instaliran (pip install pygeomag) – "
                               "upisi vrijednost rucno (--value)")
    coefficients, name = model_for(d)
    result = GeoMag(coefficients_file="wmm/" + coefficients).calculate(
        glat=lat, glon=lon, alt=0, time=decimal_year(d), allow_date_outside_lifespan=True)
    return round(result.d, ndigits), name


# ---------------------------------------------------------------------------
# the file

def is_zip(path):
    with open(path, "rb") as f:
        return f.read(4) == b"PK\x03\x04"


def load_root(path):
    if is_zip(path):
        with zipfile.ZipFile(path) as z:
            if DATA_ENTRY not in z.namelist():
                raise ValueError("zip has no %s – not a cSurvey file" % DATA_ENTRY)
            return ET.fromstring(z.read(DATA_ENTRY)), True
    return ET.parse(path).getroot(), False


def write_root(root, path, is_csz):
    """Write in place. A .csz keeps every other entry verbatim."""
    data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    tmp = path + ".tmp"
    if is_csz:
        with zipfile.ZipFile(path) as zin, \
                zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
            for info in zin.infolist():
                if info.filename != DATA_ENTRY:
                    zout.writestr(info, zin.read(info.filename))
            zout.writestr(DATA_ENTRY, data)
    else:
        with open(tmp, "wb") as f:
            f.write(data)
    os.replace(tmp, path)


def session_id(session):
    """cSession.ID (cSession.vb:198-205): yyyyMMdd_<description, spaces to _, lower>."""
    d = parse_date(session.get("date"))
    if d is None:
        return ""
    return "%s_%s" % (d.strftime("%Y%m%d"),
                      (session.get("description") or "").replace(" ", "_").lower())


def _sessions(root):
    props = root.find("properties")
    box = props.find("sessions") if props is not None else None
    return list(box) if box is not None else []


def gps_enabled(root):
    props = root.find("properties")
    return props is not None and any(g.get("enabled") == "1" for g in props.iter("gps"))


def file_state(root):
    """What the file says now: mode, the per-session declination, the arrow label."""
    props = root.find("properties")
    mode = props.get("nordcorrectionmode", "0") if props is not None else "0"
    sessions = []
    for s in _sessions(root):
        d = parse_date(s.get("date"))
        on = (mode == "1" and s.get("declinationenabled") == "1"
              and s.get("nordtype", "0") == "0")
        sessions.append({"id": session_id(s), "date": d.isoformat() if d else None,
                         "declination": _number(s.get("declination")) if on else 0.0,
                         "enabled": on})
    north = "Ng" if mode == "1" and any(s["enabled"] for s in sessions) else "Nm"
    return {"mode": int(mode) if mode.isdigit() else 0, "north": north,
            "sessions": sessions, "gps": gps_enabled(root)}


def north_label(root):
    """The north-arrow text (D2): `Ng`, or `Nm <year>` / `Nm 2024–2025`."""
    state = file_state(root)
    if state["north"] == "Ng":
        return "Ng"
    years = sorted({int(s["date"][:4]) for s in state["sessions"] if s["date"]})
    if not years:
        return "Nm"
    if len(years) == 1:
        return "Nm %d" % years[0]
    return "Nm %d%s%d" % (years[0], EN_DASH, years[-1])


def _shot_sessions(root):
    """segment id -> session id, for the shots that are not splays."""
    out = {}
    segments = root.find("segments")
    for seg in (segments if segments is not None else []):
        if seg.get("splay") == "1":
            continue
        out[seg.get("id")] = seg.get("session", "")
    return out


_BIND = re.compile(r"S([0-9a-fA-F]{8}-[0-9a-fA-F-]{27})")


def _rotatable_plan_signs(root):
    """Plan signs whose `angle` must turn with the drawing (brief §6a.2).

    Warping moves a sign's point, never its angle. Only Rotable signs (no
    `signrotatemode`, or 0) that were actually oriented (angle != 0) are turned:
    an angle of 0 is the upright default of an unoriented symbol, which should
    stay upright on the page like the texts do.
    """
    plan = root.find("plan")
    for item in (plan.iter("item") if plan is not None else ()):
        if item.get("type") != "6" or item.get("signrotatemode", "0") != "0":
            continue
        if not _number(item.get("angle")):
            continue
        points = item.find("points")
        m = _BIND.search(points.get("data", "")) if points is not None else None
        yield item, (m.group(1) if m else None)


def set_correction(root, values):
    """Switch the file to `values` ({session id: degrees}) or, with None, off.

    Returns the number of signs turned. Raises DeclinationError for a survey
    this must not touch.
    """
    if gps_enabled(root):
        raise DeclinationError("GPS je ukljucen u cSurvey datoteci – Therion bi sam dodao "
                               "deklinaciju i konvergenciju meridijana; ne diram je")
    props = root.find("properties")
    before = {s["id"]: s["declination"] for s in file_state(root)["sessions"]}
    if values is not None:
        known = set(before)
        orphan = {sid for sid in _shot_sessions(root).values() if sid not in known}
        if orphan:
            raise DeclinationError("vlakovi bez sesije (%s) ostali bi u magnetskom sjeveru"
                                   % ", ".join(sorted(o or "prazna" for o in orphan)))
        missing = known - set(values)
        if missing:
            raise DeclinationError("nema vrijednosti za sesiju %s" % ", ".join(sorted(missing)))
    props.set("nordcorrectionmode", "1" if values is not None else "0")
    if "manualdeclination" in props.attrib:      # TopoDroid's, never read by cSurvey
        del props.attrib["manualdeclination"]
    for s in _sessions(root):
        s.attrib.pop("manualdeclination", None)
        if values is None:
            s.set("declinationenabled", "0")
        else:
            s.set("nordtype", "0")
            s.set("declinationenabled", "1")
            s.set("declination", "%.2f" % values[session_id(s)])
    after = {sid: (values[sid] if values is not None else 0.0) for sid in before}

    shot_session = _shot_sessions(root)
    first = next(iter(before), None)
    turned = 0
    for item, seg in _rotatable_plan_signs(root):
        sid = shot_session.get(seg, first) if seg else first
        delta = after.get(sid, 0.0) - before.get(sid, 0.0)
        if delta:
            item.set("angle", "%.2f" % ((_number(item.get("angle")) + delta) % 360.0))
            turned += 1
    return turned


def geometry_problem(root):
    """Why the file's cached geometry does not match its declination, or None.

    Two checks (brief §6a.5), both needed:
      (a) a shot's calculated direction `<data b>` against azimuth + declination
          – catches a file whose attributes changed but was never recalculated;
      (b) a shot the sketch is bound to whose plan data is still flagged changed
          (`planpd c="1"`) – catches one recalculated without warping, where
          (a) passes because the centerline did turn.
    """
    state = file_state(root)
    decl = {s["id"]: s["declination"] for s in state["sessions"]}
    plan = root.find("plan")
    bound = set()
    for points in (plan.iter("points") if plan is not None else ()):
        bound.update(m.group(1) for m in _BIND.finditer(points.get("data", "")))
    worst, pending = 0.0, 0
    segments = root.find("segments")
    for seg in (segments if segments is not None else []):
        if seg.get("splay") == "1" or seg.get("exclude") == "1":
            continue
        data = next((x for x in seg.iter("data") if x.get("b") is not None), None)
        planpd = seg.find(".//planpd")
        if data is not None and _number(data.get("d")) and \
                _number(data.get("d")) >= GUARD_MIN_SHOT_M and \
                _number(seg.get("bearing")) is not None:
            want = _number(seg.get("bearing")) + decl.get(seg.get("session", ""), 0.0)
            diff = (_number(data.get("b")) - want + 180.0) % 360.0 - 180.0
            worst = max(worst, abs(diff))
        if planpd is not None and planpd.get("c") == "1" and seg.get("id") in bound:
            pending += 1
    if worst > GUARD_TOLERANCE_DEG:
        return ("poligon ne odgovara deklinaciji (razlika %.1f°) – datoteka nije "
                "preracunata" % worst)
    if pending:
        return ("crtez nije pomaknut za poligonom (%d vezanih vlakova ceka warping)"
                % pending)
    return None


# ---------------------------------------------------------------------------
# the cave's setting

_TRUE = {"1", "true", "da", "yes", "on", "x"}


def find_setting(path):
    """deklinacija-objekt.json governing `path` (file or folder), or None.

    Same walk as tdx_mapping.find_override: up from the file, the SB_ leaf ends it.
    """
    d = path if os.path.isdir(path) else os.path.dirname(os.path.abspath(path))
    for _ in range(4):
        cand = os.path.join(d, SETTING_NAME)
        if os.path.isfile(cand):
            return cand
        if re.match(r"^SB_0*\d+", os.path.basename(d), re.I):
            return None
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent
    return None


def load_setting(path, notes=None):
    """The setting for `path`, normalised; missing or broken -> disabled + a note."""
    notes = notes if notes is not None else []
    out = {"enabled": False, "date": None, "coords": None, "value": None, "path": None}
    found = find_setting(path)
    if not found:
        return out
    out["path"] = found
    try:
        with open(found, encoding="utf-8-sig") as f:
            raw = json.load(f)
        if not isinstance(raw, dict):
            raise ValueError("not an object")
    except (OSError, ValueError) as e:
        notes.append("%s nije citljiv (%s) – deklinacija iskljucena" % (SETTING_NAME, e))
        return out
    enabled = raw.get("enabled")
    out["enabled"] = enabled is True or (isinstance(enabled, (int, float)) and enabled == 1) \
        or (isinstance(enabled, str) and enabled.strip().lower() in _TRUE)
    if raw.get("date"):
        out["date"] = parse_date(raw["date"]) if isinstance(raw["date"], str) else None
        if out["date"] is None:
            notes.append("datum u %s nije citljiv (%r) – uzimam datum sesije"
                         % (SETTING_NAME, raw["date"]))
    out["coords"] = raw.get("coords") if isinstance(raw.get("coords"), dict) else None
    manual = raw.get("manual_value")
    out["manual_value"] = _number(manual) if manual not in (None, "") else None
    out["value"] = _number(raw.get("value"))
    out["raw"] = raw
    return out


def save_setting(folder, enabled, date=None, coords=None, manual_value=None,
                 value=None, model=None):
    """Write deklinacija-objekt.json into `folder`; returns its path."""
    data = {"enabled": bool(enabled),
            "date": date.isoformat() if isinstance(date, datetime.date) else (date or None),
            "coords": coords or None,
            "manual_value": manual_value,
            "value": value, "model": model,
            "computed": datetime.date.today().isoformat()}
    path = os.path.join(folder, SETTING_NAME)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)
    return path


# ---------------------------------------------------------------------------
# what to apply

def plan(root, date=None, coords=None, value=None, map_file=DEFAULT_MAP):
    """Per-session values to apply, without touching the file.

    Returns {"sessions": [{id, date, value, model, error}], "coords": text,
    "notes": [...], "values": {id: deg} or None when anything blocks}.
    """
    cfg = defaults(map_file)
    ndigits = int(cfg.get("round", 2))
    notes = []
    where = None
    if value is None:
        where = coords_from(coords) if coords else None
        if where is None:
            p = cfg.get("default_point") or FALLBACK_DEFAULTS["default_point"]
            where = (float(p["lat"]), float(p["lon"]),
                     "zadana tocka (sredina Hrvatske %.2f, %.2f)" % (p["lat"], p["lon"]))
            notes.append("objekt nema koordinata – racunam za sredinu Hrvatske")
    out = {"sessions": [], "coords": where[2] if where else "rucna vrijednost",
           "notes": notes, "values": {}}
    sessions = _sessions(root)
    if not sessions:
        out["values"] = None
        notes.append("datoteka nema nijedne sesije")
        return out
    for s in sessions:
        sid = session_id(s)
        d = date or parse_date(s.get("date"))
        row = {"id": sid, "date": d.isoformat() if d else None, "value": None,
               "model": None, "error": None}
        try:
            if not sid:
                raise DeclinationError("sesija bez datuma – cSurvey je ne moze povezati "
                                       "s vlakovima")
            if value is not None:
                row["value"], row["model"] = round(float(value), ndigits), "rucno"
            else:
                row["value"], row["model"] = compute(where[0], where[1], d, ndigits)
        except DeclinationError as e:
            row["error"] = str(e)
        out["sessions"].append(row)
        if row["error"] or out["values"] is None:
            out["values"] = None
        else:
            out["values"][sid] = row["value"]
    return out


# ---------------------------------------------------------------------------
# actions

def _recalc(path, lines):
    try:
        import csurvey_driver
        csurvey_driver.recalc(path, path)
        lines.append("preracunato u cSurveyu (crtez pomaknut za poligonom)")
        return True
    except Exception as e:      # DriverError, missing cSurvey, not Windows
        lines.append("PAZNJA: preracun nije uspio (%s) – otvori datoteku u cSurveyu i "
                     "pritisni F9 (Izracunaj) prije ispravljanja crteza" % e)
        return False


def apply(path, date=None, coords=None, value=None, recalc=True):
    """Switch `path` to geographic north in place. Returns report lines.

    Raises DeclinationError (file untouched) when it cannot.
    """
    root, is_csz = load_root(path)
    p = plan(root, date=date, coords=coords, value=value)
    if p["values"] is None:
        why = "; ".join(r["error"] for r in p["sessions"] if r["error"]) or "; ".join(p["notes"])
        raise DeclinationError(why)
    turned = set_correction(root, p["values"])
    write_root(root, path, is_csz)
    vals = ", ".join("%.2f°" % v for v in p["values"].values())
    lines = ["deklinacija %s (%s; %s) – nacrt u geografskom sjeveru (Ng)"
             % (vals, p["sessions"][0]["model"], p["coords"])] + p["notes"]
    if turned:
        lines.append("zakrenuto znakova: %d" % turned)
    if recalc:
        _recalc(path, lines)
    return lines


def off(path, recalc=True):
    """Back to magnetic north in place. Returns report lines."""
    root, is_csz = load_root(path)
    if file_state(root)["north"] == "Nm" and root.find("properties").get(
            "nordcorrectionmode", "0") == "0":
        return ["vec u magnetskom sjeveru (Nm) – nista za promijeniti"]
    turned = set_correction(root, None)
    write_root(root, path, is_csz)
    lines = ["deklinacija iskljucena – nacrt u magnetskom sjeveru (Nm)"]
    if turned:
        lines.append("vraceno znakova: %d" % turned)
    if recalc:
        _recalc(path, lines)
    return lines


def apply_setting(path, recalc=True, notes=None):
    """Apply the cave's own setting to `path`. (changed, lines)."""
    notes = notes if notes is not None else []
    setting = load_setting(path, notes)
    if not setting["enabled"]:
        root, _ = load_root(path)
        if file_state(root)["north"] == "Ng":
            return True, notes + off(path, recalc=recalc)
        return False, notes
    return True, notes + apply(path, date=setting["date"], coords=setting["coords"],
                               value=setting.get("manual_value"), recalc=recalc)


def apply_step(path, report=print):
    """KORAK 2's last step: the cave's setting on, so correct; off, do nothing.

    Fail-soft: a refusal is reported and KORAK 2's output stays as it was.
    """
    notes = []
    setting = load_setting(path, notes)
    for n in notes:
        report("    deklinacija: " + n)
    if not setting["enabled"]:
        return False
    try:
        for line in apply(path, date=setting["date"], coords=setting["coords"],
                          value=setting.get("manual_value")):
            report("    " + line)
        return True
    except DeclinationError as e:
        report("    PAZNJA: deklinacija nije primijenjena – %s (datoteka ostaje u Nm)" % e)
    except Exception as e:      # fail-soft: KORAK 2's own work already landed
        report("    PAZNJA: deklinacija preskocena (%s)" % e)
    return False


def show(path, date=None, coords=None, value=None):
    """Everything the dashboard shows for one file, as a dict."""
    notes = []
    setting = load_setting(path, notes)
    root, _ = load_root(path)
    state = file_state(root)
    use_coords = coords or setting["coords"]
    use_value = value if value is not None else setting.get("manual_value")
    p = plan(root, date=date or setting["date"], coords=use_coords, value=use_value)
    problem = geometry_problem(root) if state["north"] == "Ng" else None
    return {"file": os.path.abspath(path), "name": os.path.basename(path),
            "setting": {k: v.isoformat() if isinstance(v, datetime.date) else v
                        for k, v in setting.items() if k != "raw"},
            "state": state, "label": north_label(root),
            "computed": p["sessions"], "coords": p["coords"],
            "can_apply": p["values"] is not None and not state["gps"],
            "geometry_problem": problem, "notes": notes + p["notes"]}


# ---------------------------------------------------------------------------
# CLI

def _targets(args):
    if not args.sb:
        return args.input
    import sb_select
    dirs = [a for a in args.input if os.path.isdir(a)]
    if len(dirs) != 1 or len(args.input) != 1:
        print("ERROR: --sb takes exactly one folder (the intake dir) as input", file=sys.stderr)
        return None
    leaves = sb_select.resolve(dirs[0], args.sb)
    if leaves is None:
        return None
    files = sb_select.list_files(leaves, (".csz", ".csx"))
    if args.command == "show":
        return files
    postp = [f for f in files if sb_select.stem_endswith(f, sb_select.POSTP_ALL)]
    if not postp:
        print("nothing to do – u mapi nema _postp datoteke (prvo KORAK 2)")
        return None
    return [sb_select.choose(postp, root=dirs[0], prompt="Koju datoteku? ")] \
        if len(postp) > 1 else postp


def _coords_arg(args):
    if args.htrs:
        return {"src": "rucno", "x": args.htrs[0], "y": args.htrs[1]}
    if args.latlon:
        return {"src": "rucno", "lat": args.latlon[0], "lon": args.latlon[1]}
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Magnetska deklinacija: nacrt u geografskom sjeveru (Ng) ili magnetskom (Nm).")
    ap.add_argument("command", choices=["show", "apply", "off"])
    ap.add_argument("input", nargs="+", help="survey file(s), or the intake folder with --sb")
    ap.add_argument("--sb", nargs="+", metavar="BROJ",
                    help="with a folder input: that cave's SB_<broj>_... leaf")
    ap.add_argument("--date", help="survey date DD.MM.YYYY (or YYYY-MM-DD) for every session (overrides)")
    ap.add_argument("--value", type=float, help="declination in degrees, east positive")
    ap.add_argument("--htrs", nargs=2, type=float, metavar=("X", "Y"))
    ap.add_argument("--latlon", nargs=2, type=float, metavar=("LAT", "LON"))
    ap.add_argument("--no-recalc", action="store_true",
                    help="write the attributes only (then F9 in cSurvey)")
    ap.add_argument("--json", action="store_true", help="show: one JSON document")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):      # ° and – on a cp1252 console
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    date = None
    if args.date:
        date = parse_date(args.date)
        if date is None:
            print("ERROR: --date %r nije datum (DD.MM.YYYY)" % args.date, file=sys.stderr)
            return 2
    targets = _targets(args)
    if not targets:
        return 1
    coords = _coords_arg(args)
    rc = 0
    shown = []
    for f in targets:
        try:
            if args.command == "show":
                info = show(f, date=date, coords=coords, value=args.value)
                shown.append(info)
                if not args.json:
                    _print_show(info)
            elif args.command == "apply":
                if date or coords or args.value is not None:
                    lines = apply(f, date=date, coords=coords, value=args.value,
                                  recalc=not args.no_recalc)
                else:
                    setting = load_setting(f)
                    lines = apply(f, date=setting["date"], coords=setting["coords"],
                                  value=setting.get("manual_value"),
                                  recalc=not args.no_recalc)
                print("OK  %s" % f)
                for line in lines:
                    print("    " + line)
            else:
                print("OK  %s" % f)
                for line in off(f, recalc=not args.no_recalc):
                    print("    " + line)
        except DeclinationError as e:
            print("NIJE PROMIJENJENO  %s\n    %s" % (f, e))
            rc = 1
        except (OSError, ValueError, ET.ParseError) as e:
            print("ERROR  %s: %s" % (f, e), file=sys.stderr)
            rc = 1
    if args.json:
        json.dump(shown if len(shown) != 1 else shown[0], sys.stdout,
                  ensure_ascii=False, indent=2)
        print()
    return rc


def _print_show(info):
    st = info["state"]
    print("%s" % info["file"])
    print("    sada:        %s (nordcorrectionmode=%d)%s" % (
        info["label"], st["mode"], "  GPS UKLJUCEN" if st["gps"] else ""))
    for s in st["sessions"]:
        print("    sesija %-24s datum %s  deklinacija %s" % (
            s["id"] or "(bez datuma)", hr_date(s["date"]),
            "%.2f°" % s["declination"] if s["enabled"] else "iskljucena"))
    print("    koordinate:  %s" % info["coords"])
    for r in info["computed"]:
        print("    izracun:     %s  %s" % (
            hr_date(r["date"]), r["error"] or "%.2f° (%s)" % (r["value"], r["model"])))
    setting = info["setting"]
    print("    postavka:    %s" % ("ukljucena (%s)" % setting["path"] if setting["enabled"]
                                   else "iskljucena" + (" (%s)" % setting["path"]
                                                        if setting["path"] else "")))
    if info["geometry_problem"]:
        print("    PAZNJA:      %s" % info["geometry_problem"])
    for n in info["notes"]:
        print("    napomena:    %s" % n)


if __name__ == "__main__":
    sys.exit(main())
