#!/usr/bin/env python3
"""Post-import fix: make TopoDroid-imported freehand lines render their pen
decorations (Scarpata triangles, Gradiente ticks, Sporgenza marks...).

Root cause (verified 2026-07-26, run projects/0002-tdx-symbol-mapping/runs/2026-07-19-rupe-acceptance):
cSurvey stamps line decorations per straight segment and only when a single
segment is longer than the decoration width — distance does not accumulate
across segments (cClipartOnPath.vb:88-99, pDrawClipartOnLines). TopoDroid
strokes are dense flattened polylines (10-30 cm segments), so imported lines
never show decorations, while natively drawn splines (linetype=1) take the
curve branch and render fine. ConvertItem hardcodes LineType=Lines
(linetype=0) on every imported line.

Fix: rewrite linetype 0 -> 1 (Splines) on freehand-line items that carry the
TopoDroid import stamp, in a POST-IMPORT save (.csz or .csx). Point coordinates
are untouched — dense points constrain the spline, geometry stays visually
identical, decorations start rendering.

Accepts BOTH the rich .csz (zip) you get from a normal Save and the bare .csx —
whichever you saved, drag it in. Output keeps the same container (_postp.csz /
_postp.csx), and a _prep at the end of the input's name is replaced, not
stacked: x_prep.csz -> x_postp.csz. Never modifies the input. Re-open the
_postp output in cSurvey and do
all mapping there. For drag-and-drop convenience use csurvey_2_dovrsi_uvoz.bat.

It refuses a file that has NOT been imported into cSurvey yet (a raw/phone or
_prep file), telling you to import + Save As first — so you cannot run it on the
wrong step by accident.

Usage:
  python production/tools/fix_imported_linetypes.py INPUT.csx|INPUT.csz [-o OUT] [--force]
  python production/tools/fix_imported_linetypes.py FILE1 FILE2 ...   (batch / drag-drop)
  python production/tools/fix_imported_linetypes.py INTAKE --sb 1103  (pick from that cave's folder)

With --sb the input is the intake folder: the cave's SB_<broj>_... leaf is
resolved (sb_select.py), its .csz/.csx files are listed with whether each has
been imported into cSurvey yet, and you pick one by number — the no-typing path
behind a double-click on csurvey_2_dovrsi_uvoz.bat.

Cross-sections: a TopoDroid section's sketch, which cSurvey leaves on the plan
origin, is moved with its sign beside its cut, and the drawn cut line becomes
cSurvey's native plan marker (xsections.py; postimport `xsections`, default on).

Theme (project 0007, T5): when the cave's mapping names a theme (`"theme"` in
tdx-mapping-objekt.json, chosen on the dashboard's Mapiranje simbola), the
_postp is themed as the last step (theme_apply.korak2_step, names recovered
from the _prep or raw export beside it). Fail-soft: a problem is a warning and
the _postp stays unthemed. --no-theme skips it.

Declination (project 0008): when the cave's deklinacija-objekt.json is enabled
(dashboard 3N › Deklinacija), the _postp is switched to geographic north and
recalculated in cSurvey as the very last step (declination.apply_step), so the
sketch the operator then corrects is already rotated. Off (the default) changes
nothing. Fail-soft; --no-declination skips it.
"""

import argparse
import json
import os
import sys
import textwrap
import zipfile
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# The kit runs from a shared Drive folder; don't litter it with
# __pycache__ (it would sync to everyone and outlive these tools).
sys.dont_write_bytecode = True
import sb_select
import tdx_mapping
import wall_orient
import xsections

DEFAULT_MAP = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "tdx-mapping.json")

# shared cIItemSizable.SizeEnum (cIItemText.vb:20-33): signsize / textsize attr
# Properties > Centerline, persisted per survey as
# <properties><designproperties><item name=K type=T>value</item> (cPropertiesCollection.vb:167-204,
# keys from frmProperties.vb:779-816). Colours are signed ARGB ints (red -65536), pen styles are
# cPen.PenStylesEnum (Solid 0, Dash/"Hatch" 1, Dot/"Points" 2), the station sign is the combo index
# + 1 (Triangle 7). The json's `postimport.centerline` gives the values; this table gives the types.
CENTERLINE_TYPES = {
    "PlotPointSize": "single", "PlotSelectedPointSize": "single",
    "PlotPointSymbol": "integer", "PlotPointColor": "color",
    "PlotPenWidth": "single", "PlotSelectedPenWidth": "single",
    "PlotPenStyle": "integer", "PlotPenColor": "color",
    "PlotCenterlineForceColor": "integer", "PlotCenterlineVector": "integer",
    "PlotSplayPenWidth": "single", "PlotSplaySelectedPenWidth": "single",
    "PlotSplayPenStyle": "integer", "PlotSplayCrossScale": "single",
    "PlotLRUDPenWidth": "single", "PlotLRUDSelectedPenWidth": "single",
    "PlotLRUDPenStyle": "integer",
    "PlotTranslationLinePenWidth": "single", "PlotTranslationLinePenStyle": "integer",
    "PlotTranslationLinePenColor": "color",
    "SurfaceProfilePenWidth": "single", "SurfaceProfileSelectedPenWidth": "single",
    "SurfaceProfilePenStyle": "integer", "SurfaceProfilePenColor": "color",
    "PlotTextScaleFactor": "single", "PlotTextColor": "color",
    "PlotNoteTextScaleFactor": "single", "PlotNoteTextColor": "color",
}


# Scalar <item type=...> kinds cPropertiesCollection writes as plain text
# (cPropertiesCollection.vb:184-198). Fonts (citemfont/cfont) are nested
# elements, not text, and are not settable this way.
DESIGN_PROPERTY_TYPES = {"single", "double", "decimal", "integer", "long",
                         "int32", "color", "boolean", "string"}


def _design_properties(root, what):
    props = root.find("properties")
    if props is None:
        print("WARNING: no <properties> element - %s not set" % what, file=sys.stderr)
        return None
    dp = props.find("designproperties")
    if dp is None:
        dp = ET.SubElement(props, "designproperties")
    return dp


def _set_design_property(dp, name, vtype, value):
    item = None
    for cand in dp.findall("item"):
        if cand.get("name") == name:
            item = cand
            break
    if item is None:
        item = ET.SubElement(dp, "item")
        item.set("name", name)
    item.set("type", vtype)
    item.text = str(value)


def apply_centerline(root, spec):
    """Write the Centerline design properties from `spec` (name -> value).

    Makes the centerline visible while the operator fixes the sketch (user,
    2026-09-20: red stations and shots, as in their own Properties dialog).
    Returns the number of items written; unknown keys are skipped with a warning.
    """
    if not spec:
        return 0
    dp = _design_properties(root, "centerline")
    if dp is None:
        return 0
    n = 0
    for name, value in spec.items():
        vtype = CENTERLINE_TYPES.get(name)
        if vtype is None:
            print("WARNING: centerline key %r unknown - skipped" % name, file=sys.stderr)
            continue
        _set_design_property(dp, name, vtype, value)
        n += 1
    return n


def apply_design_properties(root, spec):
    """Write any survey-wide design property: `spec` is name -> {type, value}.

    The open-ended twin of apply_centerline, so a new FILE setting is one json
    entry, not a code change (production/csurvey-settings.md). The type is the
    one cSurvey itself writes for that key - read it off a csx saved after
    changing the setting in Properties.
    """
    if not spec:
        return 0
    dp = _design_properties(root, "designproperties")
    if dp is None:
        return 0
    n = 0
    for name, entry in spec.items():
        if name.startswith("_"):
            continue
        vtype = entry.get("type") if isinstance(entry, dict) else None
        if vtype not in DESIGN_PROPERTY_TYPES or "value" not in entry:
            print("WARNING: designproperties %r needs {\"type\": one of %s, "
                  "\"value\": ...} - skipped"
                  % (name, "/".join(sorted(DESIGN_PROPERTY_TYPES))), file=sys.stderr)
            continue
        value = entry["value"]
        if vtype == "boolean" and isinstance(value, bool):
            value = "True" if value else "False"
        _set_design_property(dp, name, vtype, value)
        n += 1
    return n


# Per-view display options: attributes on <options><_design.plan> etc., one
# element per view (cOptions.vb:1198-1241 writes them, :1068-1104 reads them),
# not designproperties. Properties > Centerline > Splay is `drawsplay` (0/1)
# and its combo `splaystyle` (cOptionsDesign.SplayStyleEnum, cOptions.vb:424:
# Points 0, PointsAndRays 1, Rays 2). The json's `postimport.viewoptions`
# gives view -> {attribute: value}, the view named without cSurvey's leading
# "_" (json keys starting with "_" are comments).
VIEW_NAMES = {"design.plan", "design.profile", "design.3d", "viewer.plan",
              "viewer.profile", "preview.plan", "preview.profile",
              "export.plan", "export.profile"}


def apply_view_options(root, spec):
    """Set view-option attributes from `spec` (view name -> {attr: int}).

    Returns the number of attributes written. A view cSurvey has not saved
    yet is skipped with a warning rather than invented.
    """
    if not spec:
        return 0
    opts = root.find("options")
    n = 0
    for view, attrs in spec.items():
        if view.startswith("_"):
            continue
        el = opts.find("_" + view) if opts is not None else None
        if el is None or not isinstance(attrs, dict):
            print("WARNING: viewoptions %r not in the file - skipped" % view,
                  file=sys.stderr)
            continue
        for name, value in attrs.items():
            el.set(name, str(int(value)))
            n += 1
    return n


SIZES = {"default": 0, "verysmall": 1, "small": 2, "medium": 3,
         "large": 4, "big": 4, "verylarge": 5}

# SignEnum members for the sign_sizes config (TDX-form names accepted)
SIGN_VALUES = {"continuation": 257, "narrow-end": 258, "low-end": 259,
"flowstone-choke": 260, "breakdown-choke": 261, "clay-choke": 262,
"entrance": 263, "flowstone": 513, "moonmilk": 514, "stalactite": 515,
"stalactites": 516, "stalagmite": 517, "stalagmites": 518, "pillar": 519,
"pillars": 520, "curtain": 521, "soda-straw": 522, "popcorn": 523,
"cave-pearl": 524, "disk": 525, "helictite": 526, "aragonite": 527,
"crystal": 528, "wall-calcite": 529, "gypsum": 530, "gypsum-flower": 531,
"anastomosis": 532, "karren": 533, "scallop": 534, "flute": 535,
"raft-cone": 536, "clay-tree": 537, "rimstone-pool": 538,
"rimstone-dam": 539, "archeo-material": 769, "paleo-material": 770,
"vegetable-debris": 771, "root": 772, "dig": 773, "air-draught": 774,
"water-flow": 777, "waterfall": 780, "spring": 781, "sink": 782,
"gradient": 786, "camp": 1025, "anchor": 1026, "ice": 1281, "snow": 1282,
"water": 1283, "pebbles": 1284, "clay": 1285, "raft": 1286, "guano": 1287,
"sand": 1288, "debrits": 1289, "blocks": 1290, "rock": 1291}


DATA_ENTRY = "_data.xml"


def is_zip(path):
    with open(path, "rb") as f:
        return f.read(4) == b"PK\x03\x04"


def load_root(path):
    """Return (root, is_csz). Reads _data.xml from a .csz zip, or parses .csx."""
    if is_zip(path):
        with zipfile.ZipFile(path) as z:
            if DATA_ENTRY not in z.namelist():
                raise ValueError("zip has no %s – not a cSurvey file" % DATA_ENTRY)
            return ET.fromstring(z.read(DATA_ENTRY)), True
    return ET.parse(path).getroot(), False


def write_root(root, src_path, out, is_csz):
    """Write root back, preserving the container. For .csz, copy every other
    zip entry (design PNGs, cliparts, surface DEM...) verbatim."""
    data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    if is_csz:
        with zipfile.ZipFile(src_path) as zin, \
                zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
            for info in zin.infolist():
                if info.filename == DATA_ENTRY:
                    continue
                zout.writestr(info, zin.read(info.filename))
            zout.writestr(DATA_ENTRY, data)
    else:
        with open(out, "wb") as f:
            f.write(data)


def not_yet_imported(root):
    """True if this is a raw/phone or _prep file (flat <plan>/<item>, no
    <layers>) that has NOT been through cSurvey's import + Save. Such a file
    must be imported first; running the fixer on it would silently do nothing."""
    for design in ("plan", "profile"):
        d = root.find(design)
        if d is None:
            continue
        if d.find("layers") is not None:
            return False          # native/post-import shape present
        if d.findall("item"):
            return True           # flat items, no layers -> pre-import
    return False


def import_state(path):
    """Short Croatian label for the menu: has cSurvey already saved this file?

    cSurvey stamps its own GUID into <csurvey id="..."> the first time it saves;
    a phone export and our _prep both carry an empty id and creatid="TopoDroid".
    That is a sharper signal than not_yet_imported()'s layer check, which an
    empty sketch cannot answer — but the BLOCKED gate below stays on the layer
    check, since that is what decides whether the fix would do anything.
    """
    try:
        root, _is_csz = load_root(path)
    except Exception:
        return "ne mogu procitati"
    if (root.get("id") or "").strip():
        return "spremljeno iz cSurveya - ovo dovrsavas"
    props = root.find("properties")
    phone = (props is not None
             and "topodroid" in (props.get("creatid") or "").lower())
    if phone:
        return ("pripremljeno (_prep) - prvo uvezi u cSurvey"
                if sb_select.stem_endswith(path, sb_select.PREP_ALL)
                else "s mobitela - prvo uvezi u cSurvey")
    return "nepoznato - jos nije spremljeno iz cSurveya"


def pick_by_sb(inputs, sb):
    """--sb: intake folder + Redni broj -> the file(s) to fix, or None to stop.

    The cave folder holds the phone export, the _prep, and whatever came out of
    Save As, so the menu says which of them is actually at this step — picking
    a not-yet-imported one would only earn a BLOCKED message.
    """
    dirs = [a for a in inputs if os.path.isdir(a)]
    if len(dirs) != len(inputs) or len(dirs) != 1:
        print("ERROR: --sb takes exactly one folder (the intake dir) as input",
              file=sys.stderr)
        return None
    intake = dirs[0]
    leaves = sb_select.resolve(intake, sb)
    if leaves is None:
        return None
    files = sb_select.list_files(leaves, (".csz", ".csx"),
                                 skip_suffixes=sb_select.POSTP_ALL
                                 + sb_select.RESOLVED_ALL)

    if not files:
        print("nothing to do - u toj mapi nema .csz ni .csx datoteke")
        return None
    # The file cSurvey saved is the input here; the phone export and an
    # unsaved _prep beside it are not. Ask only if that is not clear-cut.
    labels = [import_state(f) for f in files]
    saved = {f for f, lab in zip(files, labels) if lab.startswith("spremljeno")}
    return sb_select.pick(files, lambda f: f in saved, leaves, labels=labels,
                          root=intake, prompt="Koju datoteku dovrsiti? ")


def wrap_label(item, width):
    """Break a long label's text at spaces into lines of about `width`
    characters. -> True when changed."""
    text = item.get("text") or ""
    if len(text) <= width or "\n" in text or "\r" in text:
        return False
    lines = textwrap.wrap(text, width, break_long_words=False, break_on_hyphens=False)
    if len(lines) < 2:
        return False
    item.set("text", "\n".join(lines))
    return True


def recover_names(root, inp):
    """TopoDroid names of the items, recovered from the pre-import file beside
    `inp` as the theme step does. Must run on the root as loaded: recovery
    pairs items with the file on disk. -> (rows or None, pre file or None)."""
    import theme_apply          # lazy, like the theme step
    pre = theme_apply.find_pre(inp)
    if not pre:
        return None, None
    return theme_apply.recovered_names(pre, inp, root), pre


def _named(rows, names):
    """Lines (type 1) whose recovered name is in `names` or a subtype of one
    (`wall` takes wall:blocks)."""
    return [r["item"] for r in rows or ()
            if r["tdx"] and r["item"].get("type") == "1"
            and (r["tdx"] in names or r["tdx"].split(":")[0] in names)]


def unclip_named_lines(rows, names):
    """Clipping None on lines whose TopoDroid name is in `names`. An
    abyss-entrance ring is wider than the bottom's walls, which alone make the
    cave outline, so cSurvey cut it away (user, 2026-10-12). -> lines changed."""
    n = 0
    for item in _named(rows, names):
        if item.get("clippingtype") is None and not wall_orient.is_cave_area(item):
            item.set("clippingtype", "1")
            n += 1
    return n


def load_rules(inp, map_file):
    """(rules, sign_sizes, label_sizes, override) for one input file: the
    `postimport` of the shared mapping plus that cave's tdx-mapping-objekt.json."""
    cfg, override = tdx_mapping.effective_for(inp, map_file)
    rules = {"spline_linetypes": True, "nonstandard_water": False, "borders_unclipped": True,
             "label_wrap": 25, "unclipped_lines": ["abyss-entrance"],
             "cave_area": True, "cave_area_walls": ["wall"], "cave_area_rings": ["abyss-entrance"],
             "xsections": True}
    rules.update(cfg.get("postimport", {}))
    rules["_theme"] = cfg.get("theme")          # the cave's symbol theme, or None

    sign_sizes = {}
    for name, size in rules.get("sign_sizes", {}).items():
        v = SIGN_VALUES.get(name.lower())
        s = SIZES.get(str(size).lower())
        if v is None or s is None:
            print("WARNING: sign_sizes entry %r: %r ignored (unknown name "
                  "or size)" % (name, size), file=sys.stderr)
        else:
            sign_sizes[str(v)] = s
    label_sizes = {}
    for text, size in rules.get("label_sizes", {}).items():
        s = SIZES.get(str(size).lower())
        if s is None:
            print("WARNING: label_sizes entry %r ignored" % text,
                  file=sys.stderr)
        else:
            label_sizes[text] = s
    return rules, sign_sizes, label_sizes, override


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("input", nargs="+",
                    help="post-import .csz or .csx file(s) saved by cSurvey")
    ap.add_argument("-o", "--out",
                    help="output path (default: <input>_postp.<same ext>, "
                         "a trailing _prep replaced); "
                         "single input only")
    ap.add_argument("--all-lines", action="store_true",
                    help="also fix lines without a TopoDroid import stamp")
    ap.add_argument("--map", dest="map_file", default=DEFAULT_MAP,
                    help="tdx-mapping.json (its `postimport` section drives "
                         "the rules; defaults: spline_linetypes on)")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-theme", action="store_true",
                    help="do not apply the cave's symbol theme (project 0007)")
    ap.add_argument("--no-declination", action="store_true",
                    help="do not apply the cave's magnetic declination setting "
                         "(deklinacija-objekt.json, project 0008)")
    ap.add_argument("--sb", nargs="+", metavar="BROJ",
                    help="with a folder input: pick the file to fix from that "
                         "cave's SB_<broj>_... leaf (asks when there is more "
                         "than one)")
    args = ap.parse_args(argv)

    if args.sb:
        picked = pick_by_sb(args.input, args.sb)
        if picked is None:
            return 1
        args.input = picked

    if args.out and len(args.input) > 1:
        print("ERROR: -o/--out works with a single input only", file=sys.stderr)
        return 1

    batch = len(args.input) > 1
    rc = 0
    for inp in args.input:
        base, ext = os.path.splitext(inp)
        # In batch/drag-drop mode, silently skip our own outputs so a folder
        # full of files doesn't produce <name>_postp_postp on a second pass.
        if batch and sb_select.stem_endswith(inp, sb_select.POSTP_ALL):
            print("skip %s (already a _postp output)" % inp)
            continue
        if not os.path.exists(inp):
            print("ERROR: %s does not exist" % inp, file=sys.stderr)
            rc = 1
            continue

        rules, sign_sizes, label_sizes, override = load_rules(inp, args.map_file)
        if override:
            print("mapping: + prilagodba objekta %s" % override)

        try:
            root, is_csz = load_root(inp)
        except (ET.ParseError, ValueError, zipfile.BadZipFile) as e:
            print("ERROR: cannot read %s (%s) – is it really a cSurvey file?"
                  % (inp, e), file=sys.stderr)
            rc = 1
            continue

        # BLOCKER: wrong step. A raw/phone or _prep file has no cSurvey <layers>
        # yet; the fixer would silently change nothing. Stop and say what to do.
        if not_yet_imported(root):
            print("BLOCKED: %s has NOT been imported into cSurvey yet.\n"
                  "  Do the IMPORT step first:\n"
                  "    1. Open this file in cSurvey.\n"
                  "    2. File > Save As  (any name; .csz or .csx both fine).\n"
                  "  Then run this step on THAT saved file." % inp,
                  file=sys.stderr)
            rc = 1
            continue

        out = args.out or (sb_select.postp_base(inp) + sb_select.POSTP + ext)
        if os.path.abspath(out) == os.path.abspath(inp):
            print("ERROR: output must differ from input (%s)" % inp,
                  file=sys.stderr)
            rc = 1
            continue
        if os.path.exists(out) and not args.force:
            print("ERROR: %s exists (use --force)" % out, file=sys.stderr)
            rc = 1
            continue

        # Names first, on the root as loaded (recovery pairs items with the
        # file on disk); then an earlier run's hidden cave area goes.
        rows = pre = None
        named_note = None
        if rules.get("unclipped_lines") or rules.get("cave_area"):
            try:                        # fail-soft: needs the pre-import file
                rows, pre = recover_names(root, inp)
            except Exception as e:
                named_note = "imena linija: preskoceno (%s)" % e
        if rules.get("unclipped_lines") and named_note is None:
            if pre is None:
                named_note = ("nema izvornog TopoDroid ili _prep fajla uz ovaj: rub ulaza "
                              "u jamu (abyss-entrance) i posebni zidovi ostaju rezani po obrisu spilje")
            else:
                n = unclip_named_lines(rows, set(rules["unclipped_lines"]))
                if n:
                    named_note = "rub ulaza u jamu (abyss-entrance) bez rezanja: %d" % n
        wall_orient.remove_cave_area(root)

        # Cross-sections: cSurvey leaves a TopoDroid section's sketch on the
        # plan origin; move it (with its sign) beside its cut and replace the
        # drawn cut line by cSurvey's own plan marker (xsections.py).
        xs_lines = []
        if rules.get("xsections", True):
            try:
                xs_lines = xsections.describe(xsections.fix(root))
            except Exception as e:      # fail-soft: the other fixes still land
                xs_lines = ["presjeci: preskoceno (%s)" % e]

        fixed_lines = fixed_water = fixed_sizes = imported_seen = unclipped = wrapped = 0
        for design in ("plan", "profile"):
            d = root.find(design)
            if d is None:
                continue
            layers = d.find("layers")
            if layers is None:
                continue
            for item in layers.iter("item"):
                dr = item.find("datarow")
                imported = dr is not None and (dr.text or "").startswith("TopoDroid|")
                if imported:
                    imported_seen += 1
                if not (imported or args.all_lines):
                    continue
                if (rules.get("spline_linetypes")
                        and item.get("type") == "1"
                        and item.get("linetype") == "0"):
                    item.set("linetype", "1")
                    fixed_lines += 1
                # Lines on the Borders layer (border, and wall:blocks/debris/ice
                # mapped to it) are cut to the merged wall outline by default
                # (cClipping.vb:300): a line outside the cave, or a wall's
                # decoration on the outer side, vanishes. Clipping None keeps
                # them whole; a clippingtype already set is the operator's
                # (user, 2026-10-10, project 0007 r13).
                if (rules.get("borders_unclipped")
                        and item.get("type") == "1"
                        and item.get("layer") == wall_orient.LAYER_BORDERS
                        and item.get("clippingtype") is None):
                    item.set("clippingtype", "1")
                    unclipped += 1
                # Long labels: cSurvey never wraps a label, but prints a line
                # break in `text` as a new line, centred (cItemText.Render ->
                # GraphicsPath.AddString; ss5 print, 2026-10-10). Break at
                # spaces to about `label_wrap` characters; text already holding
                # a break is the operator's.
                if (item.get("type") == "8" and rules.get("label_wrap")
                        and wrap_label(item, rules["label_wrap"])):
                    wrapped += 1
                if (rules.get("nonstandard_water")
                        and item.get("type") == "3"
                        and item.get("category") == "64"):
                    brush = item.find("brush")
                    if brush is not None and brush.get("type") == "2":
                        brush.set("type", "6")  # Water -> NotStandardWater
                        fixed_water += 1
                # Only where no size is set yet: a `signsize` already on the item
                # is the operator's choice (re-running KORAK 2 on a corrected _postp

                # shrank a hand-sized entrance arrow, 2026-09-20).
                if (item.get("type") == "6"
                        and item.get("sign") in sign_sizes
                        and item.get("signsize") is None):
                    item.set("signsize", str(sign_sizes[item.get("sign")]))
                    fixed_sizes += 1
                if (item.get("type") == "8"
                        and item.get("text") in label_sizes):
                    item.set("textsize", str(label_sizes[item.get("text")]))
                    fixed_sizes += 1

        # Walls: merge a fresh import's wall strokes into one cave border, and
        # in every merged border reverse the strokes that run against the rest
        # and put the sequences in chain order, so the fill closes mouths
        # instead of cutting across passages (wall_orient.py, project 0006).
        wall_lines = []
        if rules.get("wall_orientation", True):
            try:
                wall_lines = wall_orient.describe(
                    wall_orient.fix(root, reorder=rules.get("wall_reorder", True),
                                    merge=rules.get("wall_merge", True)))
            except Exception as e:      # fail-soft: the other fixes still land
                wall_lines = ["zidovi: provjera smjera preskocena (%s)" % e]

        # The cave area cSurvey clips to: a hidden outline of every wall kind
        # and the inside of each pit entrance ring, so what lies inside them
        # is no longer cut (project 0007, findings/walls-and-clipping.md §4).
        if rules.get("cave_area") and rows is not None:
            try:
                wall_lines += wall_orient.describe(wall_orient.build_cave_area(
                    root, _named(rows, set(rules.get("cave_area_walls") or ())),
                    _named(rows, set(rules.get("cave_area_rings") or ()))))
            except Exception as e:      # fail-soft
                wall_lines.append("podrucje spilje: preskoceno (%s)" % e)

        centerline_set = (apply_centerline(root, rules.get("centerline"))
                          + apply_design_properties(root, rules.get("designproperties"))
                          + apply_view_options(root, rules.get("viewoptions")))

        write_root(root, inp, out, is_csz)
        print("OK  %s\n    %d line(s) -> splines, %d water area(s) -> "
              "non-standard brush, %d size(s) applied, %d design propert%s set"
              % (out, fixed_lines, fixed_water, fixed_sizes, centerline_set,
                 "y" if centerline_set == 1 else "ies"))
        if wrapped:
            print("    duge oznake prelomljene u vise redaka: %d" % wrapped)
        if named_note:
            print("    " + named_note)
        if unclipped:
            print("    rubne linije bez rezanja po obrisu spilje: %d" % unclipped)
        for line in xs_lines + wall_lines:
            print("    " + line)
        if rules.get("_theme") and not args.no_theme:
            import theme_apply          # lazy: KORAK 2 works without the theme tools
            theme_apply.korak2_step(out, rules["_theme"])
        if not args.no_declination:
            # Last, after every XML fix: it recalculates in cSurvey, which warps the
            # bound sketch onto the rotated centerline (project 0008, brief §4.2).
            # Off for this cave (the default) -> nothing happens, output unchanged.
            import declination          # lazy, fail-soft inside
            declination.apply_step(out)
        if imported_seen == 0 and not args.all_lines:
            print("    NOTE: no TopoDroid-imported items found in this file. "
                  "If it wasn't a TopoDroid import, nothing here needed fixing.")
        elif fixed_lines == 0 and rules.get("spline_linetypes"):
            print("    NOTE: lines were already splines – nothing to change "
                  "(safe to have re-run).")
    return rc


if __name__ == "__main__":
    sys.exit(main())
