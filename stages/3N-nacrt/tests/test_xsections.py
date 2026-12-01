"""xsections — KORAK 2's cross-section step: a TopoDroid section's sketch, left on
the plan origin by cSurvey's import, moves with its sign beside its cut, and the
drawn cut line becomes cSurvey's own plan marker.

The synthetic cave: one leg A(0,0) -> B(10,0) down a 2 m passage (wall strokes
y=-1 and y=+1). Section "xx1" was cut across it at x=4 (drawn line (4,-3) ->
(4,3)); its sign sits by the line's lower end, its sketch is a 2 x 2 m box drawn
around the section's own station, i.e. around (0, 0) - exactly how a GUI import
leaves it (cer-1p, 2026-11-29).
"""

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "production" / "tools"
sys.path.insert(0, str(TOOLS))

import fix_imported_linetypes as fixer  # noqa: E402
import wall_orient as wo  # noqa: E402
import xsections as xs  # noqa: E402

SEG = "11111111-1111-1111-1111-111111111111"
XID = "22222222-2222-2222-2222-222222222222"
CUT = '<item layer="2" name="xsection -direction both -id xx1" cave="C" branch="" type="1" category="3" linetype="0"><pen type="3" /><points data="4.00 -3.00 B 4.00 3.00 " /></item>'


def _sketch(dx=0.0, dy=0.0):
    # two open strokes of the section's outline, bound to the section
    def d(pts):
        return " ".join("%.2f %.2f %s" % (x + dx, y + dy, f) for x, y, f in pts) + " "
    one = d([(-1, -1, "BS" + XID), (1, -1, "S"), (1, 1, "S")])
    two = d([(1, 1.1, "BS" + XID), (-1, 1, "S"), (-1, -0.9, "S")])
    return "".join('<item layer="5" cave="C" branch="" crosssection="%s" binddesigntype="1" type="4" category="1">'
                   '<pen type="1" /><points data="%s" /></item>' % (XID, data) for data in (one, two))


def _csx(cut=CUT, segment=SEG, walls_extra="", sketch=None, marker=""):
    sketch = _sketch() if sketch is None else sketch
    seg_attr = ' segment="%s"' % segment if segment else ""
    return ET.fromstring(
        '<csurvey><properties origin="A" />'
        '<segments><segment id="%s" from="A" to="B" distance="10" bearing="90" /></segments>'
        '<crosssections><crosssection id="%s" design="0" crosssection="0"%s /></crosssections>'
        '<calculate><ts>'
        '<t n="A"><p x="0" y="0" z="0" d="0" /><tcons><tcon n="B"><p x="0" y="0" z="0" d="0" /></tcon></tcons></t>'
        '<t n="B"><p x="10" y="0" z="0" d="10" /><tcons><tcon n="A"><p x="10" y="0" z="0" d="10" /></tcon></tcons></t>'
        '</ts></calculate>'
        '<plan><layers>'
        '<layer name="Water and floor morphologies" type="2"><items>%s</items></layer>'
        '<layer name="Borders" type="5"><items>'
        '<item layer="5" cave="C" branch="" type="4" category="1"><pen type="1" /><points data="0.00 -1.00 B 10.00 -1.00 " /></item>'
        '<item layer="5" cave="C" branch="" type="4" category="1"><pen type="1" /><points data="10.00 1.00 B 0.00 1.00 " /></item>'
        '%s%s</items></layer>'
        '<layer name="Signs" type="6"><items>'
        '<item layer="6" name="xx1" cave="C" branch="" type="9" category="96" text="xx1"%s>'
        '<points data="4.20 3.40 S%s " /></item>'
        '</items></layer>'
        '</layers></plan><profile /></csurvey>'
        % (SEG, XID, marker, cut, walls_extra, sketch, seg_attr, SEG))


def _sketch_points(root):
    return [(float(p["x"]), float(p["y"]))
            for it in root.iter("item") if it.get("crosssection") == XID
            and not (it.get("name") or "").startswith(xs.STYLE_NAME)
            for p in wo.parse_points(it.find("points").get("data"))[1]]


def _anchor(root):
    it = next(i for i in root.iter("item") if i.get("type") == "9")
    p = wo.parse_points(it.find("points").get("data"))[1][0]
    return it, (float(p["x"]), float(p["y"])), p["bind"]


def _markers(root):
    return [i for i in root.iter("item") if i.get("type") == xs.MARKER_TYPE]


def test_the_sketch_and_its_sign_move_beside_the_cut_together():
    root = _csx()
    rows = xs.fix(root)
    assert rows[0]["moved"]
    _it, anchor, bind = _anchor(root)
    # past the line's lower end (4, 3), outward, the box's near side XS_GAP clear
    assert anchor == (4.0, 3.0 + xs.XS_GAP + 1.0)
    assert bind == SEG                                  # still bound to its shot
    pts = _sketch_points(root)
    assert min(y for _x, y in pts) == anchor[1] - 1.0   # drawn around the station: moved by it
    assert all(it.get("crosssection") == XID for it in root.iter("item") if it.get("binddesigntype") == "1")


def test_the_drawn_cut_becomes_a_native_plan_marker_where_it_crosses_the_shot():
    root = _csx()
    rows = xs.fix(root)
    assert rows[0]["marker"] == "A–B"
    (m,) = _markers(root)
    assert m.get("category") == xs.MARKER_CATEGORY
    assert float(m.get("plandelta")) == 0.0             # drawn square to the shot
    assert float(m.get("left")) == 1.0 and float(m.get("right")) == 1.0   # ticks start at the walls
    signs = root.find("plan/layers/layer[@type='6']/items").findall("item")
    assert root.find("crosssections/crosssection").get("planmarker") == str(signs.index(m))
    anchor, _p, _b = _anchor(root)
    assert anchor.get("markerposition") == "0.400"
    assert not [i for i in root.iter("item") if (i.get("name") or "").startswith("xsection")]


def test_a_slanted_cut_turns_the_marker_and_reaches_the_walls_along_it():
    root = _csx(cut=CUT.replace("4.00 -3.00 B 4.00 3.00", "3.00 -3.00 B 5.00 3.00"))
    xs.fix(root)
    (m,) = _markers(root)
    assert abs(float(m.get("plandelta")) - (-18.43)) < 0.01  # atan(2/6), clockwise is +
    assert abs(float(m.get("left")) - 1.05) < 0.01           # 1 m / cos(18.43)


def test_a_second_run_changes_nothing():
    root = _csx()
    xs.fix(root)
    before = ET.tostring(root)
    rows = xs.fix(root)
    assert ET.tostring(root) == before
    assert not rows[0]["moved"] and rows[0]["marker"] is None and rows[0]["notes"] == []


def test_a_wall_in_the_way_sends_the_section_to_the_other_end_of_the_cut():
    wall = '<item layer="5" cave="C" branch="" type="4" category="1"><pen type="1" /><points data="0.00 5.00 B 10.00 5.00 " /></item>'
    root = _csx(walls_extra=wall)
    xs.fix(root)
    _it, anchor, _b = _anchor(root)
    assert anchor == (4.0, -3.0 - xs.XS_GAP - 1.1)          # the sketch reaches y=+1.1 on that side


def test_no_room_anywhere_still_moves_the_sketch_and_says_so(monkeypatch):
    monkeypatch.setattr(xs, "RING_MAX", 10.0)              # the field below is wider
    walls = "".join('<item layer="5" cave="C" branch="" type="4" category="1"><pen type="1" />'
                    '<points data="-50.00 %d.00 B 50.00 %d.00 " /></item>' % (y, y) for y in range(-30, 31, 2))
    root = _csx(walls_extra=walls)
    rows = xs.fix(root)
    assert rows[0]["moved"]
    assert any("rucno" in n for n in rows[0]["notes"])


def test_without_a_drawn_cut_the_sketch_goes_to_its_sign_and_gets_no_marker():
    root = _csx(cut="")
    rows = xs.fix(root)
    _it, anchor, _b = _anchor(root)
    assert anchor == (4.2, 3.4)
    assert min(x for x, _y in _sketch_points(root)) == 4.2 - 1.0
    assert not _markers(root) and rows[0]["marker"] is None


def test_a_section_not_bound_to_a_shot_keeps_its_drawn_cut():
    root = _csx(segment=None)
    rows = xs.fix(root)
    assert rows[0]["moved"] and not _markers(root)
    assert [i for i in root.iter("item") if (i.get("name") or "").startswith("xsection")]
    assert any("linija reza ostaje" in n for n in rows[0]["notes"])


def test_a_sketch_already_moved_by_hand_is_left_where_it_is():
    root = _csx(sketch=_sketch(20.0, 20.0))
    before = _sketch_points(root)
    rows = xs.fix(root)
    assert not rows[0]["moved"] and _sketch_points(root) == before


def test_the_wall_merge_leaves_section_strokes_alone():
    root = _csx()
    D = root.find("plan")
    assert all(not wo.is_section_item(it) for _ii, it in wo.borders_items(D, sections=False))
    assert len(wo.borders_items(D)) == 4                  # indices still the layer's own
    before = [ET.tostring(i) for i in root.iter("item") if i.get("crosssection")]
    wo.fix(root)
    assert [ET.tostring(i) for i in root.iter("item") if i.get("crosssection")] == before


def test_korak2_places_sections_and_reports_them(tmp_path, capsys):
    src = tmp_path / "SB_0001_test.csx"
    ET.ElementTree(_csx()).write(src, encoding="utf-8")
    out = tmp_path / "out.csx"
    assert fixer.main([str(src), "-o", str(out), "--no-theme"]) == 0
    root = ET.parse(out).getroot()
    assert root.find("crosssections/crosssection").get("planmarker") is not None
    said = capsys.readouterr().out
    assert "presjeci premjesteni uz liniju reza: xx1" in said
    assert "oznaka presjeka u tlocrtu: xx1 (vlak A–B)" in said


def test_a_section_never_lands_on_or_inside_one_already_placed():
    # cer-1p 2026-11-29: xx4's cut-line push found no room and it fell back onto
    # xx1; a box swallowing the new spot whole must count as taken too.
    local = [(-1.0, -1.0), (1.0, 1.0)]
    cut = ((4.0, -3.0), (4.0, 3.0))
    free, ok = xs._place_origin((4.2, 3.4), local, cut, [])
    assert ok and free == (4.0, 3.0 + xs.XS_GAP + 1.0)
    big = (-30.0, 2.0, 30.0, 30.0)                         # covers that end and its whole push
    other, ok = xs._place_origin((4.2, 3.4), local, cut, [], taken=[big])
    assert ok and other == (4.0, -3.0 - xs.XS_GAP - 1.0)   # the cut's other end
    both = [big, (-30.0, -30.0, 30.0, -2.0)]
    o, ok = xs._place_origin((4.2, 3.4), local, cut, [], taken=both)
    box = (o[0] - 1, o[1] - 1, o[0] + 1, o[1] + 1)
    assert ok and not any(xs._boxes_meet(xs._grow(box, xs.CLEARANCE), t) for t in both)
    assert abs(o[1]) < 2.0                                 # beside the cut end, off both boxes


def test_two_sections_cut_at_the_same_place_end_up_apart():
    root = _csx()
    xsecs = root.find("crosssections")
    XID2 = "33333333-3333-3333-3333-333333333333"
    ET.SubElement(xsecs, "crosssection", id=XID2, design="0", crosssection="1")
    signs = root.find("plan/layers/layer[@type='6']/items")
    signs.append(ET.fromstring('<item layer="6" name="xx2" cave="C" branch="" type="9" category="96" text="xx2" segment="%s">'
                               '<points data="4.30 3.50 S%s " /></item>' % (SEG, SEG)))
    walls = root.find("plan/layers/layer[@type='5']/items")
    for it in ET.fromstring("<x>%s</x>" % _sketch().replace(XID, XID2)):
        walls.append(it)
    cut2 = ET.fromstring(CUT.replace("xx1", "xx2"))
    root.find("plan/layers/layer[@type='2']/items").append(cut2)
    rows = xs.fix(root)
    assert [r["moved"] for r in rows] == [True, True] and not any(r["notes"] for r in rows)
    boxes = [xs._bbox([(float(p["x"]), float(p["y"])) for it in root.iter("item") if it.get("crosssection") == x
                       for p in wo.parse_points(it.find("points").get("data"))[1]]) for x in (XID, XID2)]
    assert not xs._boxes_meet(*boxes)


def test_the_section_sign_gets_a_small_red_cross_and_its_shot_name():
    # user, 2026-12-01: cSurvey's black 4 m cross at the station -> a 1 m cross
    # in the centerline's red, the shot's name beside it, the section name larger
    root = _csx()
    rows = xs.fix(root)
    assert rows[0]["styled"]
    anchor_item, (ax, ay), _b = _anchor(root)
    assert anchor_item.get("crosswidth") == "0.00" and anchor_item.get("crossheight") == "0.00"
    assert anchor_item.get("textsize") == xs.SECTION_TEXTSIZE
    tag = xs.STYLE_NAME + XID
    (cross,) = [i for i in root.iter("item") if i.get("name") == tag and i.get("type") == "1"]
    assert cross.find("pen").get("color") == xs.CROSS_COLOR and cross.get("crosssection") == XID
    _m, pts = wo.parse_points(cross.find("points").get("data"))
    xs_ = sorted(float(p["x"]) for p in pts)
    assert xs_[0] == ax - xs.CROSS_ARM and xs_[-1] == ax + xs.CROSS_ARM
    assert all(p["bind"] == XID for p in pts)              # moves with the section's sketch
    (label,) = [i for i in root.iter("item") if i.get("name") == tag and i.get("type") == "8"]
    assert label.get("text") == "A–B" and label.find("font").get("color") == xs.CROSS_COLOR
    (m,) = _markers(root)
    assert m.get("textsizeenabled") == "1" and m.get("textsize") == xs.SECTION_TEXTSIZE
    before = ET.tostring(root)
    assert not xs.fix(root)[0]["styled"] and ET.tostring(root) == before   # once only
