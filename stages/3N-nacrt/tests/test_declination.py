"""declination.py — magnetic declination for a survey (project 0008).

A synthetic two-session `.csx` built in-process (the nacrt_finish pattern)
covers the XML side; the model side checks pygeomag against NOAA values taken
once with projects/0008-magnetic-declination/noaa_check.py (2026-12-01).
"""

import datetime
import json
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "production" / "tools"
sys.path.insert(0, str(TOOLS))

import declination as dec  # noqa: E402

D = datetime.date

S1 = "11111111-1111-1111-1111-111111111111"
S2 = "22222222-2222-2222-2222-222222222222"
SPLAY = "33333333-3333-3333-3333-333333333333"


def make_csx(path, *, mode="0", gps="0", second_date="2025.07.02", sign_angle="30.00",
             sign_mode=None, data_b=None, planpd_c=None):
    """Two sessions (TopoDroid and cSurvey date formats), one shot each, a splay,
    a bound border and a bound oriented sign."""
    sign_mode_attr = ' signrotatemode="%s"' % sign_mode if sign_mode else ""
    b1 = data_b if data_b is not None else 10.0
    c_attr = ' c="%s"' % planpd_c if planpd_c else ""
    xml = f"""<?xml version="1.0" encoding="utf-8"?>
<csurvey version="1.14" id="synthetic">
  <properties nordcorrectionmode="{mode}" manualdeclination="0">
    <sessions>
      <session date="2024-06-18T00:00:00.0000000" description="Prvi dan" nordtype="0" declinationenabled="0" declination="0.00" />
      <session date="{second_date}" description="drugi" nordtype="0" declinationenabled="0" declination="0.00" />
    </sessions>
    <gps enabled="{gps}" refpointonorigin="1" />
  </properties>
  <segments>
    <segment id="{S1}" from="A" to="B" distance="5.00" bearing="10.00" session="20240618_prvi_dan">
      <data /><olddata /><data st="B" sf="A" d="5.0" b="{b1}" /><planpd{c_attr} fpx="0" fpy="0" tpx="1" tpy="-5" />
    </segment>
    <segment id="{S2}" from="B" to="C" distance="4.00" bearing="100.00" session="{dec.session_id(ET.Element('s', date=second_date, description='drugi'))}">
      <data st="C" sf="B" d="4.0" b="100.0" /><planpd fpx="1" fpy="-5" tpx="5" tpy="-5" />
    </segment>
    <segment id="{SPLAY}" from="A" to="A(0)" distance="1.00" bearing="0.00" splay="1" exclude="1" session="20240618_prvi_dan" />
  </segments>
  <plan>
    <layers>
      <layer type="5"><items>
        <item type="1" category="16"><points data="0.00 0.00 BS{S1} 1.00 -5.00 S " /></item>
      </items></layer>
      <layer type="6"><items>
        <item type="6" category="80" sign="263" angle="{sign_angle}"{sign_mode_attr}><points data="4.00 -5.00 S{S2} " /></item>
        <item type="6" category="80" sign="1"><points data="0.50 -2.00 S{S1} " /></item>
        <item type="8" category="81" text="ps" textrotatemode="1"><points data="1.00 1.00 " /></item>
      </items></layer>
    </layers>
  </plan>
  <profile><layers /></profile>
</csurvey>
"""
    Path(path).write_text(xml, encoding="utf-8")
    return Path(path)


def root_of(path):
    return dec.load_root(str(path))[0]


def sessions(root):
    return list(root.find("properties/sessions"))


# ---------------------------------------------------------------------------
# dates


@pytest.mark.parametrize("text, want", [
    ("2025.06.18", D(2025, 6, 18)),                       # TopoDroid
    ("2025-06-18T00:00:00.0000000", D(2025, 6, 18)),      # cSurvey
    ("2025-06-18", D(2025, 6, 18)),
    ("18.6.2025.", D(2025, 6, 18)),                       # Excel/Word, people
    (" 18. 06. 2025", D(2025, 6, 18)),
    ("2025.02.30", None), ("", None), (None, None), ("lipanj 2025", None),
])
def test_parse_date(text, want):
    assert dec.parse_date(text) == want


def test_date_problem_bounds():
    today = D(2026, 12, 1)
    assert dec.date_problem(D(2010, 1, 1), today) is None
    assert dec.date_problem(D(2026, 12, 1), today) is None
    assert "2010" in dec.date_problem(D(2009, 12, 31), today)
    assert "buducnosti" in dec.date_problem(D(2026, 12, 2), today)
    assert "nedostaje" in dec.date_problem(None, today)
    assert "2029" in dec.date_problem(D(2030, 1, 2), D(2031, 1, 1))


def test_decimal_year():
    assert dec.decimal_year(D(2025, 1, 1)) == 2025.0
    assert dec.decimal_year(D(2024, 7, 2)) == pytest.approx(2024.5, abs=0.001)


# ---------------------------------------------------------------------------
# coordinates


@pytest.mark.parametrize("x, y, lat, lon", [
    # from pyproj EPSG:3765 -> 4326, 2026-12-01
    (345000, 5010000, 45.2129, 14.5266),
    (620000, 4730000, 42.7004, 17.9647),
])
def test_htrs_to_wgs84_matches_pyproj(x, y, lat, lon):
    got = dec.htrs_to_wgs84(x, y)
    assert got == pytest.approx((lat, lon), abs=1e-4)
    assert dec.htrs_to_wgs84(y, x) == got          # either order of the pair


def test_coords_from_tolerates_excel_and_word():
    lat, lon, text = dec.coords_from({"src": "SB", "x": "345 000,0", "y": "5010000"})
    assert (round(lat, 3), round(lon, 3)) == (45.213, 14.527)
    assert "SB" in text
    assert dec.coords_from({"lat": "45,3", "lon": 14.4})[:2] == (45.3, 14.4)
    assert dec.coords_from({"x": 12, "y": 34}) is None
    assert dec.coords_from("nonsense") is None


# ---------------------------------------------------------------------------
# the model


@pytest.mark.parametrize("lat, lon, day, noaa", [
    # NOAA calculator, 2026-12-01 (WMM for 2025, IGRF before — see noaa_check.py)
    (45.33, 14.45, D(2025, 6, 18), 4.568),
    (44.55, 15.30, D(2018, 8, 13), 3.890),
    (43.33, 17.05, D(2012, 5, 1), 3.340),
])
def test_compute_agrees_with_noaa(lat, lon, day, noaa):
    pytest.importorskip("pygeomag")
    value, model = dec.compute(lat, lon, day, 4)
    assert value == pytest.approx(noaa, abs=0.1)
    assert model.startswith("WMM20")


def test_compute_refuses_bad_dates():
    with pytest.raises(dec.DeclinationError):
        dec.compute(45, 15, D(2009, 1, 1))
    with pytest.raises(dec.DeclinationError):
        dec.compute(45, 15, datetime.date.today() + datetime.timedelta(days=1))


def test_model_for_picks_the_release():
    assert dec.model_for(D(2014, 12, 31))[1] == "WMM2010"
    assert dec.model_for(D(2019, 1, 1))[1] == "WMM2015v2"
    assert dec.model_for(D(2025, 1, 1))[1] == "WMM2025"


# ---------------------------------------------------------------------------
# the file


def test_session_id_is_csurveys():
    s = ET.Element("session", date="2024-06-18T00:00:00", description="Prvi dan")
    assert dec.session_id(s) == "20240618_prvi_dan"
    assert dec.session_id(ET.Element("session", date="")) == ""


def test_state_and_label_of_a_magnetic_file(tmp_path):
    root = root_of(make_csx(tmp_path / "a.csx"))
    st = dec.file_state(root)
    assert st["north"] == "Nm" and st["mode"] == 0 and not st["gps"]
    assert [s["date"] for s in st["sessions"]] == ["2024-06-18", "2025-07-02"]
    assert dec.north_label(root) == "Nm 2024–2025"          # en dash
    one = root_of(make_csx(tmp_path / "b.csx", second_date="2024.09.01"))
    assert dec.north_label(one) == "Nm 2024"


def test_apply_sets_cSurveys_own_attributes_and_turns_oriented_signs(tmp_path):
    f = make_csx(tmp_path / "a.csx")
    lines = dec.apply(str(f), value=4.5, recalc=False)
    root = root_of(f)
    props = root.find("properties")
    assert props.get("nordcorrectionmode") == "1"
    assert "manualdeclination" not in props.attrib
    for s in sessions(root):
        assert (s.get("nordtype"), s.get("declinationenabled"), s.get("declination")) \
            == ("0", "1", "4.50")
    signs = [i for i in root.iter("item") if i.get("type") == "6"]
    assert signs[0].get("angle") == "34.50"           # oriented: turned with the drawing
    assert signs[1].get("angle") is None              # upright default: stays upright
    assert dec.north_label(root) == "Ng"
    assert any("Ng" in line for line in lines)


def test_apply_is_idempotent_and_off_round_trips(tmp_path):
    f = make_csx(tmp_path / "a.csx")
    dec.apply(str(f), value=4.5, recalc=False)
    once = f.read_bytes()
    dec.apply(str(f), value=4.5, recalc=False)
    assert f.read_bytes() == once
    dec.apply(str(f), value=3.0, recalc=False)       # a changed value turns by the delta
    assert [i for i in root_of(f).iter("item") if i.get("sign") == "263"][0].get("angle") == "33.00"
    dec.off(str(f), recalc=False)
    root = root_of(f)
    assert root.find("properties").get("nordcorrectionmode") == "0"
    assert all(s.get("declinationenabled") == "0" for s in sessions(root))
    assert [i for i in root.iter("item") if i.get("sign") == "263"][0].get("angle") == "30.00"
    assert dec.north_label(root) == "Nm 2024–2025"
    assert dec.off(str(f), recalc=False)[0].startswith("vec u magnetskom")


def test_fixed_signs_are_left_alone(tmp_path):
    f = make_csx(tmp_path / "a.csx", sign_mode="1")
    dec.apply(str(f), value=4.5, recalc=False)
    assert [i for i in root_of(f).iter("item") if i.get("sign") == "263"][0].get("angle") == "30.00"


def test_per_session_values_from_the_model(tmp_path):
    pytest.importorskip("pygeomag")
    f = make_csx(tmp_path / "a.csx")
    dec.apply(str(f), coords={"src": "SB", "lat": 45.33, "lon": 14.45}, recalc=False)
    v1, v2 = (float(s.get("declination")) for s in sessions(root_of(f)))
    assert v1 == pytest.approx(dec.compute(45.33, 14.45, D(2024, 6, 18))[0])
    assert v2 == pytest.approx(dec.compute(45.33, 14.45, D(2025, 7, 2))[0])
    assert v1 != v2


def test_the_default_point_is_used_with_a_note(tmp_path):
    pytest.importorskip("pygeomag")
    root = root_of(make_csx(tmp_path / "a.csx"))
    p = dec.plan(root)
    assert p["values"] is not None
    assert any("sredinu Hrvatske" in n for n in p["notes"])


@pytest.mark.parametrize("kwargs, why", [
    ({"gps": "1"}, "GPS"),
    ({"second_date": ""}, "bez datuma"),
])
def test_refusals_leave_the_file_untouched(tmp_path, kwargs, why):
    f = make_csx(tmp_path / "a.csx", **kwargs)
    before = f.read_bytes()
    with pytest.raises(dec.DeclinationError) as e:
        dec.apply(str(f), value=4.5, recalc=False)
    assert why in str(e.value)
    assert f.read_bytes() == before


def test_an_old_date_is_refused(tmp_path):
    pytest.importorskip("pygeomag")
    f = make_csx(tmp_path / "a.csx", second_date="2008.05.01")
    with pytest.raises(dec.DeclinationError, match="2010"):
        dec.apply(str(f), coords={"lat": 45, "lon": 15}, recalc=False)
    # an operator-corrected date unblocks it
    dec.apply(str(f), coords={"lat": 45, "lon": 15}, date=D(2018, 5, 1), recalc=False)


def test_a_csz_keeps_its_other_entries(tmp_path):
    csx = make_csx(tmp_path / "a.csx")
    csz = tmp_path / "a.csz"
    with zipfile.ZipFile(csz, "w") as z:
        z.writestr("_data.xml", csx.read_bytes())
        z.writestr("_data/cliparts/x.svg", b"<svg/>")
    dec.apply(str(csz), value=4.5, recalc=False)
    with zipfile.ZipFile(csz) as z:
        assert z.read("_data/cliparts/x.svg") == b"<svg/>"
        assert b'nordcorrectionmode="1"' in z.read("_data.xml")


def test_a_failed_recalc_still_writes_and_says_F9(tmp_path, monkeypatch):
    import csurvey_driver
    monkeypatch.setattr(csurvey_driver, "recalc",
                        lambda *a, **k: (_ for _ in ()).throw(csurvey_driver.DriverError("no cSurvey")))
    f = make_csx(tmp_path / "a.csx")
    lines = dec.apply(str(f), value=4.5)
    assert root_of(f).find("properties").get("nordcorrectionmode") == "1"
    assert any("F9" in line for line in lines)


# ---------------------------------------------------------------------------
# the 3a guard


def test_guard_passes_a_recalculated_file(tmp_path):
    f = make_csx(tmp_path / "a.csx", mode="1", data_b=14.5)
    dec.apply(str(f), value=4.5, recalc=False)
    # the fixture's second shot was "calculated" magnetic; make it match too
    root = root_of(f)
    for seg in root.find("segments"):
        for d in seg.iter("data"):
            if d.get("b") == "100.0":
                d.set("b", "104.5")
    assert dec.geometry_problem(root) is None


def test_guard_catches_a_file_never_recalculated(tmp_path):
    f = make_csx(tmp_path / "a.csx")
    dec.apply(str(f), value=4.5, recalc=False)
    assert "nije preracunata" in dec.geometry_problem(root_of(f))


def test_guard_catches_a_recalc_that_did_not_warp(tmp_path):
    f = make_csx(tmp_path / "a.csx", data_b=14.5, planpd_c="1")
    dec.apply(str(f), value=4.5, recalc=False)
    root = root_of(f)
    for d in root.iter("data"):
        if d.get("b") == "100.0":
            d.set("b", "104.5")
    assert "warping" in dec.geometry_problem(root)


# ---------------------------------------------------------------------------
# the cave's setting


def test_setting_is_found_up_to_the_sb_leaf(tmp_path):
    leaf = tmp_path / "SB_0042_Jama" / "sub"
    leaf.mkdir(parents=True)
    f = make_csx(leaf / "a_postp.csx")
    assert dec.load_setting(str(f))["enabled"] is False
    dec.save_setting(str(tmp_path / "SB_0042_Jama"), True, coords={"src": "SB", "x": 1, "y": 2})
    assert dec.load_setting(str(f))["enabled"] is True
    (tmp_path / dec.SETTING_NAME).write_text('{"enabled": true}', encoding="utf-8")
    other = tmp_path / "SB_7_X"
    other.mkdir()
    assert dec.find_setting(str(other)) is None        # the leaf ends the walk


@pytest.mark.parametrize("text, enabled, date", [
    ('{"enabled": "DA", "date": "18.6.2025."}', True, D(2025, 6, 18)),
    ('﻿{"enabled": 1}', True, None),                 # BOM from Notepad
    ('{"enabled": false, "date": "nikad"}', False, None),
    ('{"enabled": tru', False, None),                     # broken -> disabled + note
    ('[1, 2]', False, None),
])
def test_setting_is_read_tolerantly(tmp_path, text, enabled, date):
    (tmp_path / dec.SETTING_NAME).write_text(text, encoding="utf-8")
    notes = []
    s = dec.load_setting(str(tmp_path), notes)
    assert (s["enabled"], s["date"]) == (enabled, date)


def test_apply_step_does_nothing_when_off(tmp_path):
    f = make_csx(tmp_path / "SB_1_X_postp.csx")
    before = f.read_bytes()
    assert dec.apply_step(str(f), report=lambda *_: None) is False
    assert f.read_bytes() == before


def test_apply_step_applies_the_setting_and_is_fail_soft(tmp_path, monkeypatch):
    import csurvey_driver
    monkeypatch.setattr(csurvey_driver, "recalc", lambda *a, **k: None)
    f = make_csx(tmp_path / "a_postp.csx")
    dec.save_setting(str(tmp_path), True, manual_value=4.5)
    said = []
    assert dec.apply_step(str(f), report=said.append) is True
    assert dec.north_label(root_of(f)) == "Ng"
    g = make_csx(tmp_path / "b_postp.csx", gps="1")
    assert dec.apply_step(str(g), report=said.append) is False
    assert any("GPS" in line for line in said)


def test_show_json_cli(tmp_path, capsys):
    f = make_csx(tmp_path / "a.csx")
    assert dec.main(["show", str(f), "--json", "--value", "4"]) == 0
    info = json.loads(capsys.readouterr().out)
    assert info["label"] == "Nm 2024–2025"
    assert info["can_apply"] is True
    assert [r["value"] for r in info["computed"]] == [4.0, 4.0]
