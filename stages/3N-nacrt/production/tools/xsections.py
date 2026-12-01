#!/usr/bin/env python3
"""KORAK 2 step: put TopoDroid cross-sections where they were cut.

What cSurvey does with a TopoDroid section (cImportTopoDroidHelper.vb:351-379):
the `point section` becomes a cItemCrossSection sign (the *anchor*, Signs
layer) and the sketch nested in it is converted with a `Location` of
SizeF(0, 0) (:366, the real offset is commented out). The sketch keeps the
section's own coordinates - the station at (0, 0) - so it lands on the plan
ORIGIN. Its points are bound to the cross-section's pseudo-segment, which sits
on the anchor (cItemCrossSection.vb:996-1006); only a warp would carry the
sketch over, and a GUI open never warps (cSurvey.vb Load ->
oCalc.Calculate(False)). Once cSurvey has saved the file the misplacement is
stable: a later recalc moves nothing (verified 2026-11-29 on cer-1p, headless).

So the fix lives here, on the SAVED file (KORAK 2), never in KORAK 1: a
pre-translated raw file is shifted a second time by any Calculate(True)
(the headless driver's recalc) - verified, double offset.

Per section (decisions of 2026-11-29, docs/design-decisions.md):
  * placement - the sketch and its anchor move together beside the cut: along
    TopoDroid's drawn cut line, past the end the anchor sits at, until the
    sketch clears that end by XS_GAP. The anchor is the section's station, so
    cSurvey's own splay border and reference cross stay right; dragging the
    anchor in cSurvey still drags the sketch (MoveBindedObjects).
  * cut line - TopoDroid's drawn `line section` imports as a dashed presumed
    border named "xsection ... -id <name>" (cImportTopoDroidHelper.vb:226-235).
    It is replaced by cSurvey's native plan marker (cItemPlanCrossSectionMarker)
    on the anchor's shot, at the point where the drawn line crosses it, turned
    to the drawn line's angle, its ticks starting at the walls.

Idempotent: a sketch counts as misplaced only while its extent covers the
origin and not its anchor; a section that already has a plan marker gets no
second one. Profile sections are placed the same way; their cut line stays
(only the plan marker is built).

Stdlib only, like its siblings: it travels into the operator kit.
"""

import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import wall_orient                                              # noqa: E402

# m; gap between the drawn cut line's end and the nearest point of the moved
# sketch. One metre keeps the anchor's label (TopLeft, 2 m) off the plan walls
# on the cer-1p sample without pushing the section far from its cut.
XS_GAP = 1.0
# m; slack around the sketch's extent for "is the origin / the anchor in it".
# A section is drawn around its station, but the station may sit just outside
# the drawn walls (a wall-hugging station).
ORIGIN_SLACK = 1.0
# The marker's place on its shot is kept off the stations themselves.
MIN_POS, MAX_POS = 0.02, 0.98
# A wall further from the shot than this many times the drawn line's own reach
# is not the passage wall the cut meant (the ray left the cave).
WALL_REACH = 2.0
# Placement search: the sketch is pushed outward along the cut in STEP_PUSH
# steps, up to MAX_PUSH past its first spot, from either end of the cut, until
# its box (grown by CLEARANCE) touches no wall, no shot or splay and no other
# placed section. cer-1p's xx5 needed it: past the anchor's end it lay on the
# side passage at station 13 (2026-11-29 print).
STEP_PUSH = 0.5
MAX_PUSH = 20.0
CLEARANCE = 0.5
# When the cut-line push finds no room (big sections, a crowded side passage:
# cer-1p's xx4 landed on xx1, 2026-11-29), the sketch's centre is searched on
# rings around the cut's end - RING_STEP m apart, RING_ANGLES directions each,
# the outward direction of the cut tried first - out to RING_MAX m. Placed
# sections count as solid boxes, so they never overlap or nest.
RING_STEP = 1.0
RING_ANGLES = 24
RING_MAX = 200.0

# The section's own sign (user, 2026-12-01). cSurvey draws a 4 x 4 m cross at
# the section's station - where the survey line pierces the section plane -
# with a hard-coded black pen (cPaintObjects.vb:47, ProfileCrossPen). It is
# switched off (crosswidth/crossheight 0) and redrawn as a small cross in the
# centerline's red, with the shot's name beside it, both bound to the section
# like its sketch so they move with it. The name is drawn larger, on the
# sketch (`textsize`) and on the plan marker (`textsizeenabled` + `textsize`).
CROSS_ARM = 0.5                   # m; half of each red arm
CROSS_COLOR = "-65536"            # ARGB red, as the centerline (tdx-mapping PlotPenColor)
SHOT_LABEL_OFFSET = (0.9, 0.7)    # m, east and south of the station
SECTION_TEXTSIZE = "4"            # cIItemText.SizeEnum.Large (2x)
STYLE_NAME = "presjek:"           # name prefix of the items this step adds

SIGNS_LAYER = "6"                 # cLayers.LayerTypeEnum.Signs
CROSSSECTION_TYPE = "9"           # cIItem.cItemTypeEnum.CrossSection
MARKER_TYPE = "29"                # cIItem.cItemTypeEnum.CrossSectionMarker
MARKER_CATEGORY = "80"            # cItemCategoryEnum.Sign (&H50), as CreatePlanMarker
DESIGN_CODE = {"plan": "0", "profile": "1"}
CUT_LINE_PREFIX = "xsection "
_CUT_ID = re.compile(r"-id\s+(\S+)")


def is_xsection(item):
    """An item of a cross-section's own sketch (bound to it, not to the cave)."""
    return item.get("binddesigntype") == "1" or bool(item.get("crosssection"))


# ---------------------------------------------------------------------------
# geometry


def _fmt(v):
    return "%.2f" % v


def _az(dx, dy):
    """Azimuth (deg, clockwise from north) of a plan vector; plan y points south."""
    return math.degrees(math.atan2(dx, -dy)) % 360.0


def _unit_az(az):
    r = math.radians(az)
    return math.sin(r), -math.cos(r)


def _line_cross(p, q, a, b):
    """(t along p->q, s along a->b) where the two infinite lines meet, or None."""
    rx, ry = q[0] - p[0], q[1] - p[1]
    sx, sy = b[0] - a[0], b[1] - a[1]
    den = rx * sy - ry * sx
    if abs(den) < 1e-9:
        return None
    qpx, qpy = a[0] - p[0], a[1] - p[1]
    return (qpx * sy - qpy * sx) / den, (qpx * ry - qpy * rx) / den


def _ray_hit(c, u, polys):
    """Distance from c along unit u to the nearest crossing with any polyline."""
    best = None
    far = (c[0] + u[0], c[1] + u[1])
    for poly in polys:
        for a, b in zip(poly, poly[1:]):
            hit = _line_cross(c, far, a, b)
            if hit is None:
                continue
            t, s = hit
            if t > 1e-6 and -1e-9 <= s <= 1 + 1e-9 and (best is None or t < best):
                best = t
    return best


# ---------------------------------------------------------------------------
# reading the saved file


def _layers(D):
    layers = D.find("layers") if D is not None else None
    return layers.findall("layer") if layers is not None else []


def _layer_items(layer):
    items_el = layer.find("items")
    return items_el if items_el is not None else layer


def _signs_items(D):
    for layer in _layers(D):
        if layer.get("type") == SIGNS_LAYER:
            return _layer_items(layer)
    return None


def _points(item):
    el = item.find("points")
    if el is None:
        return "", []
    return wall_orient.parse_points(el.get("data") or "")


def _xy(p):
    return float(p["x"]), float(p["y"])


def _plan_stations(root):
    out = {}
    ts = root.find("calculate/ts")
    for t in (ts.findall("t") if ts is not None else []):
        p = t.find("p")
        if p is None or not t.get("n"):
            continue
        try:
            out[t.get("n")] = (float(p.get("x") or 0.0), float(p.get("y") or 0.0))
        except ValueError:
            continue
    return out


def _cut_lines(D):
    """{section name: (layer items element, item)} for TopoDroid's drawn cut lines."""
    out = {}
    for layer in _layers(D):
        holder = _layer_items(layer)
        for item in holder.findall("item"):
            name = item.get("name") or ""
            if item.get("type") == "1" and name.startswith(CUT_LINE_PREFIX):
                m = _CUT_ID.search(name)
                if m:
                    out[m.group(1)] = (holder, item)
    return out


def _wall_polys(D):
    polys = []
    for _ii, item in wall_orient.borders_items(D):
        if (item.get("type") != wall_orient.AREA_TYPE or is_xsection(item)
                or wall_orient.is_cave_area(item)):
            continue
        _m, pts = _points(item)
        for a, b in wall_orient.sequence_ranges(pts) if pts else []:
            polys.append([_xy(p) for p in pts[a:b + 1]])
    return polys


def _joined_layers(D):
    """Layer type codes that `<pointsjoins>` refer to; an item there is not deleted."""
    pj = D.find("pointsjoins")
    out = set()
    for j in (pj.findall("pointsjoin") if pj is not None else []):
        for ref in (j.get("data") or "").split():
            out.add(ref.split(",")[0])
    return out


# ---------------------------------------------------------------------------
# the step


def _bbox(xys):
    xs = [p[0] for p in xys]
    ys = [p[1] for p in xys]
    return min(xs), min(ys), max(xs), max(ys)


def _inside(pt, box, slack):
    return (box[0] - slack <= pt[0] <= box[2] + slack
            and box[1] - slack <= pt[1] <= box[3] + slack)


def _misplaced(box, anchor):
    """Left on the plan origin by the import: covers the origin, not its anchor."""
    return (_inside((0.0, 0.0), box, ORIGIN_SLACK)
            and (anchor is None or not _inside(anchor, box, ORIGIN_SLACK)))


def _anchor_xy(sign_items, xs):
    try:
        pts = _points(sign_items[int(xs.get("crosssection"))])[1]
    except (TypeError, ValueError, IndexError):
        return None
    return _xy(pts[0]) if pts else None


def _seg_hits_box(a, b, box):
    """Does segment a-b touch the axis-aligned box (x0, y0, x1, y1)?"""
    x0, y0, x1, y1 = box
    if max(a[0], b[0]) < x0 or min(a[0], b[0]) > x1 or max(a[1], b[1]) < y0 or min(a[1], b[1]) > y1:
        return False
    if _inside(a, box, 0.0) or _inside(b, box, 0.0):
        return True
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for c, d in zip(corners, corners[1:] + corners[:1]):
        hit = _line_cross(a, b, c, d)
        if hit is not None and 0.0 <= hit[0] <= 1.0 and 0.0 <= hit[1] <= 1.0:
            return True
    return False


def _grow(box, by):
    return box[0] - by, box[1] - by, box[2] + by, box[3] + by


def _boxes_meet(a, b):
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def _clear(box, obstacles, taken=()):
    """No obstacle segment and no taken box within CLEARANCE of `box`."""
    grown = _grow(box, CLEARANCE)
    if any(_boxes_meet(grown, t) for t in taken):
        return False
    return not any(_seg_hits_box(a, b, grown) for a, b in obstacles)


def _place_origin(anchor, local, cut, obstacles, taken=()):
    """Where the section's station goes -> ((x, y), clear?).

    `local` = the sketch's points in section coordinates; `cut` = the drawn
    line's two ends, or None; `obstacles` = [(a, b)] segments to keep clear of;
    `taken` = boxes of sections already in place.

    1. Along the cut: each end is tried (the anchor's end first); the sketch is
       pushed outward from it until clear, and the end needing the shorter push
       wins. Without a cut line the anchor itself is tried.
    2. Failing that, rings of growing radius around the cut's end (or the
       anchor), the cut's outward direction first; the first clear spot wins.
    3. Nothing clear within RING_MAX: the first spot of step 1, not clear."""
    box0 = _bbox(local)
    at = lambda o: (box0[0] + o[0], box0[1] + o[1], box0[2] + o[0], box0[3] + o[1])  # noqa: E731
    if cut is None:
        if _clear(at(anchor), obstacles, taken):
            return anchor, True
        return _ring(anchor, (0.0, -1.0), box0, at, obstacles, taken, anchor)
    p, q = cut
    if math.hypot(p[0] - anchor[0], p[1] - anchor[1]) > math.hypot(q[0] - anchor[0], q[1] - anchor[1]):
        p, q = q, p                                   # p: the end the anchor sits at
    L = math.hypot(p[0] - q[0], p[1] - q[1])
    if L < 1e-6:
        return anchor, True
    first = None
    best = None                                       # (push, origin)
    for end, other in ((p, q), (q, p)):
        u = ((end[0] - other[0]) / L, (end[1] - other[1]) / L)   # outward, past `end`
        d0 = XS_GAP - min(x * u[0] + y * u[1] for x, y in local)
        steps = int(MAX_PUSH / STEP_PUSH) + 1
        for k in range(steps):
            d = d0 + k * STEP_PUSH
            o = (end[0] + u[0] * d, end[1] + u[1] * d)
            if first is None:
                first = o
            if best is not None and k * STEP_PUSH >= best[0]:
                break
            if _clear(at(o), obstacles, taken):
                best = (k * STEP_PUSH, o)
                break
    if best is not None:
        return best[1], True
    return _ring(p, ((p[0] - q[0]) / L, (p[1] - q[1]) / L), box0, at, obstacles, taken, first)


def _ring(centre, u, box0, at, obstacles, taken, fallback):
    """Step 2 of _place_origin: the sketch's box centre on rings around `centre`."""
    cx, cy = (box0[0] + box0[2]) / 2.0, (box0[1] + box0[3]) / 2.0
    base = math.atan2(u[1], u[0])
    # the first ring already keeps the box off `centre` itself
    r = XS_GAP + max(box0[2] - box0[0], box0[3] - box0[1]) / 2.0
    while r <= RING_MAX:
        for k in range(RING_ANGLES):
            # outward first, then alternately either side of it
            turn = (k + 1) // 2 * (1 if k % 2 else -1) * 2.0 * math.pi / RING_ANGLES
            a = base + turn
            o = (centre[0] + r * math.cos(a) - cx, centre[1] + r * math.sin(a) - cy)
            if _clear(at(o), obstacles, taken):
                return o, True
        r += RING_STEP
    return fallback, False


def _obstacles(root, D, design):
    """Wall strokes (no section sketches), shots and splays of one design, as segments."""
    segs = []
    for _ii, item in wall_orient.borders_items(D, sections=False):
        if wall_orient.is_cave_area(item):
            continue
        _m, pts = _points(item)
        for a, b in wall_orient.sequence_ranges(pts) if pts else []:
            poly = [_xy(p) for p in pts[a:b + 1]]
            segs.extend(zip(poly, poly[1:]))
    for _kind, a, b, _w in wall_orient.survey_lines(root, design):
        segs.append((a, b))
    return segs


def _marker(root, D, anchor_item, cut, stations):
    """The marker's numbers, or (None, why)."""
    seg_id = anchor_item.get("segment")
    if not seg_id:
        return None, "presjek nije vezan uz vlak"
    seg = next((s for s in root.iter("segment") if s.get("id") == seg_id), None)
    if seg is None or seg.get("from") not in stations or seg.get("to") not in stations:
        return None, "vlak presjeka nije izracunat"
    a, b = stations[seg.get("from")], stations[seg.get("to")]
    p, q = cut
    hit = _line_cross(a, b, p, q)
    if hit is None:
        return None, "linija reza je usporedna s vlakom"
    t = min(max(hit[0], MIN_POS), MAX_POS)
    c = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
    # cSurvey draws the marker across Bearing - 90 + plandelta
    # (cItemPlanCrossSectionMarker.vb:559); a line has no sense, so the delta is
    # folded into (-90, 90].
    base = _az(b[0] - a[0], b[1] - a[1]) - 90.0
    delta = (_az(q[0] - p[0], q[1] - p[1]) - base) % 180.0
    if delta > 90.0:
        delta -= 180.0
    axis = _unit_az(base + delta)
    polys = _wall_polys(D)
    reach = []
    for sign in (1, -1):
        u = (sign * axis[0], sign * axis[1])
        drawn = max(0.0, max((e[0] - c[0]) * u[0] + (e[1] - c[1]) * u[1] for e in cut))
        wall = _ray_hit(c, u, polys)
        reach.append(wall if wall is not None and wall <= WALL_REACH * max(drawn, 0.5) else drawn)
    # cSurvey's `left` runs along +axis (centre + (0, -left) turned by the
    # angle, :576), +axis being the from->to bearing - 90. Checked on the print
    # 2026-11-29 for a shot walked forwards (cer-1p 6-7) AND one walked
    # backwards from the origin (0-1, walls 0.85 / 3.04 m): both need no swap.
    left, right = reach
    return dict(position=t, delta=delta, left=left, right=right, center=c,
                shot="%s–%s" % (seg.get("from"), seg.get("to"))), None


def _sketch_items(D, xid):
    """The section's own drawing - not the cross and label `_style` adds."""
    return [it for it in D.iter("item") if it.get("crosssection") == xid
            and not (it.get("name") or "").startswith(STYLE_NAME)]


def _shot_name(root, anchor_item):
    seg_id = anchor_item.get("segment")
    seg = next((x for x in root.iter("segment") if x.get("id") == seg_id), None) if seg_id else None
    if seg is None or not seg.get("from") or not seg.get("to"):
        return None
    return "%s–%s" % (seg.get("from"), seg.get("to"))


def _append(holder, el):
    kids = holder.findall("item")
    el.tail = kids[-1].tail if kids else "\n"
    holder.append(el)


def _style(root, D, xs_el, anchor_item, signs):
    """The red cross and the shot's name at the section's station, the name
    larger. Once per section (the added items carry STYLE_NAME). -> done?"""
    xid = xs_el.get("id")
    tag = STYLE_NAME + xid
    if any(it.get("name") == tag for it in D.iter("item")):
        return False
    _m, a_pts = _points(anchor_item)
    if not a_pts:
        return False
    x, y = _xy(a_pts[0])
    anchor_item.set("crosswidth", "0.00")
    anchor_item.set("crossheight", "0.00")
    if anchor_item.get("textsize") is None:
        anchor_item.set("textsize", SECTION_TEXTSIZE)
    sketch = next(iter(_sketch_items(D, xid)), None)
    holder = None
    for layer in _layers(D):
        if sketch is not None and sketch in list(_layer_items(layer)):
            holder = _layer_items(layer)
    if holder is None:
        holder = signs
    common = {"cave": anchor_item.get("cave") or "", "branch": anchor_item.get("branch") or "",
              "crosssection": xid, "binddesigntype": "1", "name": tag}
    bind = "S" + xid
    cross = holder.makeelement("item", dict(common, layer=sketch.get("layer") if sketch is not None else SIGNS_LAYER,
                                            type="1", category="3", linetype="0", clippingtype="1"))
    pen = cross.makeelement("pen", {"type": "99", "name": tag, "color": CROSS_COLOR, "style": "0",
                                    "width": "0.00", "decorationstyle": "0",
                                    "decorationspacepercentage": "100.0",
                                    "decorationalignment": "0", "decorationscale": "1.00"})
    pen.append(pen.makeelement("clipart", {"data": ""}))
    cross.append(pen)
    a = CROSS_ARM
    data = "%s %s B%s %s %s %s %s %s B%s %s %s %s " % (
        _fmt(x - a), _fmt(y), bind, _fmt(x + a), _fmt(y), bind,
        _fmt(x), _fmt(y - a), bind, _fmt(x), _fmt(y + a), bind)
    cross.append(cross.makeelement("points", {"data": data}))
    _append(holder, cross)
    shot = _shot_name(root, anchor_item)
    if shot:
        # Large, like the red station numbers (the default printed half their size)
        label = signs.makeelement("item", dict(common, layer=SIGNS_LAYER, type="8", category="81",
                                               text=shot, textsize=SECTION_TEXTSIZE))
        label.append(label.makeelement("brush", {"type": "7"}))
        label.append(label.makeelement("points", {"data": "%s %s %s " % (
            _fmt(x + SHOT_LABEL_OFFSET[0]), _fmt(y + SHOT_LABEL_OFFSET[1]), bind)}))
        # TrigPoint's font (cItemFonts.vb:40: default face and size, bold) in red
        label.append(label.makeelement("font", {"type": "99", "name": tag, "color": CROSS_COLOR,
                                                "fontname": "", "fontsize": "0.00", "fontbold": "1"}))
        _append(signs, label)
    return True


def _add_marker(signs, anchor_item, m):
    el = signs.makeelement("item", {
        "layer": anchor_item.get("layer") or SIGNS_LAYER,
        "cave": anchor_item.get("cave") or "",
        "branch": anchor_item.get("branch") or "",
        "type": MARKER_TYPE, "category": MARKER_CATEGORY,
        "textshow": "1", "plandeltaenabled": "1",
        "plandelta": _fmt(m["delta"]),
        "textsizeenabled": "1", "textsize": SECTION_TEXTSIZE,
        "left": _fmt(m["left"]), "right": _fmt(m["right"]),
    })
    pts = el.makeelement("points", {"data": "%s %s " % (_fmt(m["center"][0]), _fmt(m["center"][1]))})
    el.append(pts)
    kids = signs.findall("item")
    el.tail = kids[-1].tail if kids else "\n"
    signs.append(el)
    return len(signs.findall("item")) - 1


def fix(root):
    """Place every misplaced section and give plan sections their marker. -> report rows."""
    rows = []
    xsecs = root.find("crosssections")
    if xsecs is None:
        return rows
    stations = _plan_stations(root)
    for design, code in DESIGN_CODE.items():
        D = root.find(design)
        signs = _signs_items(D)
        if signs is None:
            continue
        sign_items = signs.findall("item")
        cuts = _cut_lines(D)
        joined = _joined_layers(D)
        obstacles = None                              # built on the first misplaced section
        # boxes of the sketches that stay where they are (placed on an earlier
        # run, or moved by hand): the sections placed now keep off them too
        taken = []
        for xs in xsecs.findall("crosssection"):
            if xs.get("design") != code:
                continue
            pts = [_xy(p) for it in _sketch_items(D, xs.get("id")) for p in _points(it)[1]]
            if pts and not _misplaced(_bbox(pts), _anchor_xy(sign_items, xs)):
                taken.append(_bbox(pts))
        for xs in xsecs.findall("crosssection"):
            if xs.get("design") != code:
                continue
            try:
                anchor_item = sign_items[int(xs.get("crosssection"))]
            except (TypeError, ValueError, IndexError):
                continue
            if anchor_item.get("type") != CROSSSECTION_TYPE:
                continue
            name = anchor_item.get("name") or anchor_item.get("text") or "?"
            row = dict(design=design, name=name, moved=False, marker=None, styled=False, notes=[])
            rows.append(row)
            a_meta, a_pts = _points(anchor_item)
            if not a_pts:
                row["notes"].append("presjek bez polozaja")
                continue
            anchor = _xy(a_pts[0])
            sketch = _sketch_items(D, xs.get("id"))
            parsed = [(it, _points(it)) for it in sketch]
            local = [_xy(p) for _it, (_m, pts) in parsed for p in pts]
            cut_entry = cuts.get(name)
            cut = None
            if cut_entry is not None:
                _m, cpts = _points(cut_entry[1])
                if len(cpts) >= 2:
                    cut = (_xy(cpts[0]), _xy(cpts[-1]))

            if local:
                if _misplaced(_bbox(local), anchor):
                    if obstacles is None:
                        obstacles = _obstacles(root, D, design)
                    (ox, oy), clear = _place_origin(anchor, local, cut, obstacles, taken)
                    taken.append(_bbox([(ox + x, oy + y) for x, y in local]))
                    if not clear:
                        row["notes"].append("nema slobodnog mjesta uz rez – presjek pomakni rucno")
                    for it, (meta, pts) in parsed:
                        for p in pts:
                            p["x"], p["y"] = _fmt(float(p["x"]) + ox), _fmt(float(p["y"]) + oy)
                        it.find("points").set("data", wall_orient.serialize_points(meta, pts))
                    a_pts[0]["x"], a_pts[0]["y"] = _fmt(ox), _fmt(oy)
                    anchor_item.find("points").set("data", wall_orient.serialize_points(a_meta, a_pts[:1]))
                    row["moved"] = True

            if row["moved"] or not (local and _misplaced(_bbox(local), anchor)):
                row["styled"] = _style(root, D, xs, anchor_item, signs)
            if design != "plan" or cut is None:
                continue
            if xs.get("planmarker") is not None:      # a re-run: the marker is there
                continue
            m, why = _marker(root, D, anchor_item, cut, stations)
            if m is None:
                row["notes"].append(why + " – linija reza ostaje nacrtana")
                continue
            xs.set("planmarker", str(_add_marker(signs, anchor_item, m)))
            if abs(m["position"] - 0.5) > 1e-4:
                anchor_item.set("markerposition", "%.3f" % m["position"])
            row["marker"] = m["shot"]
            holder, line = cut_entry
            if line.get("layer") in joined:
                row["notes"].append("linija reza je spojena s drugom linijom – ostaje, obrisi je rucno")
            else:
                holder.remove(line)
    return rows


def describe(rows):
    """Operator lines (Croatian, plain ASCII letters like the other KORAK 2 lines)."""
    out = []
    moved = [r["name"] for r in rows if r["moved"]]
    marked = ["%s (vlak %s)" % (r["name"], r["marker"]) for r in rows if r["marker"]]
    if moved:
        out.append("presjeci premjesteni uz liniju reza: %s" % ", ".join(moved))
    if marked:
        out.append("oznaka presjeka u tlocrtu: %s" % ", ".join(marked))
    styled = [r["name"] for r in rows if r.get("styled")]
    if styled:
        out.append("presjeci: crveni kriz i ime vlaka uz stanicu presjeka: %s" % ", ".join(styled))
    for r in rows:
        for note in r["notes"]:
            out.append("presjek %s: %s" % (r["name"], note))
    return out
