#!/usr/bin/env python3
"""Pick the print scale of each design and arrange both on the 4S sastavnica page.

T4 of projects/0004-nacrt-finishing. cSurvey prints **one design per sheet**,
always centred, so the Nacrt is made by printing plan and profile separately at
a *fixed* scale and composing them onto the 4S sastavnica A4 (T3). This module
is the chooser in between: given the two bounding boxes in metres it answers
"which scale for each, and where on the page" — never by rescaling a drawing,
only by picking among SCALES.

The scale of a design is written into `_preview.plan` / `_preview.profile` as
`scalemode`, which is the print dialog's **combo index**, not a denominator:
1 = 1:100, 2 = 1:200, 3 = 1:250, 4 = 1:300, 5 = 1:500 (brief 2.1); 1:400 is not
on the dialog's list, so it is written as the custom entry: scalemode 99 plus
`scale="400"` (frmPreview.vb:694-700 restores it, :1160 prints with it).

The rules are the user's, 2026-09-20 (brief 3.4, amended the same day after
reviewing the drawn proposals): scale per design (profile 1:200 with plan 1:100
is the common case), profile primary, plan promoted to a larger scale when the
two bboxes differ drastically — but **never more than one rung of the ladder
apart** (user, 2026-09-20: 1:500 beside 1:250 is two rungs, since 1:300 and
1:400 sit between), so the reader switches scale at most once per sheet; gaps and margins respected;
semi-automatic — the tool proposes, the operator may pick an alternative from
the numbered menu.

Stdlib only, no imports from the rest of the repo, like its siblings in this
folder: it travels into the operator kit beside the tools that call it.

    python nacrt_layout.py <plan_w> <plan_h> <profile_w> <profile_h>   # metres
"""

from __future__ import annotations

import sys
from dataclasses import dataclass

# --- page geometry -------------------------------------------------------
#
# A4 portrait, the same page 4S renders the sastavnica on: 595.28 x 841.89 pt
# = 210 x 297 mm. The title block sits in the upper-left; its extent is the
# bounding rectangle of the sixteen cells of template v2 listed in
# stages/4S-sastavnica/docs/sastavnica-design.md ("Cell geometry") — leftmost
# x0 39.85 (crtali / ekipa / istrazili), topmost y0 41.46, rightmost x1 291.43,
# bottommost y1 154.40, all in PDF points with y growing downward, that is
# 251.58 x 112.94 pt. 1 pt = 25.4/72 mm. Mirrors 4S's addresses.BLOCK; this
# tool ships in the csx kit and cannot import it.

PT_MM = 25.4 / 72.0

A4_PORTRAIT_MM = (210.0, 297.0)

_BLOCK_PT = (39.85, 41.46, 291.43, 154.40)  # x0, y0, x1, y1

# cSurvey scalemode = the print dialog's combo index (0 fit, 1 1:100, 2 1:200,
# 3 1:250, 4 1:300, 5 1:500, 6 1:1000, 99 custom + `scale`). 1:250 joined the
# ladder on the user's review of the drawn proposals, 2026-09-20: a 40 m
# profile misses 1:200 by 10 mm and dropping it straight to 1:300 gives away
# more than it must. 1:400 followed the same day; it has no combo entry, so it
# goes out as the custom scale (99) with `scale="400"`.
SCALES = (100, 200, 250, 300, 400, 500)
SCALEMODE = {100: 1, 200: 2, 250: 3, 300: 4, 400: 99, 500: 5}

# A drawing counts as "tall and narrow" above this aspect (height / width).
TALL_ASPECT = 1.3
# "Drastically different" bboxes: profile's larger dimension over the plan's.
DRASTIC_RATIO = 1.6
# How far apart the two designs' scales may be on one sheet: at most this many
# rungs of SCALES (user, 2026-09-20, twice: "one step apart in the ladder" —
# 1:200 with 1:100 yes, 1:500 with 1:250 no, because 1:300 and 1:400 lie between).
MAX_STEP = 1

_EPS = 1e-9
_ARRANGEMENTS = ("vertical", "side_by_side")
_HR = {"vertical": "okomito", "side_by_side": "jedno uz drugo"}


@dataclass(frozen=True)
class BBox:
    """A design's extent in metres, read off the survey XML. Origin is irrelevant."""

    width: float
    height: float

    @property
    def larger(self):
        return max(self.width, self.height)

    @property
    def aspect(self):
        return self.height / self.width


@dataclass(frozen=True)
class Placement:
    """A rectangle on the A4 page, millimetres, origin top-left."""

    x: float
    y: float
    width: float
    height: float

    @property
    def right(self):
        return self.x + self.width

    @property
    def bottom(self):
        return self.y + self.height

    def overlaps(self, other, tol=0.0):
        return (self.x < other.right - tol and other.x < self.right - tol
                and self.y < other.bottom - tol and other.y < self.bottom - tol)


TITLE_BLOCK_MM = Placement(
    x=round(_BLOCK_PT[0] * PT_MM, 2),
    y=round(_BLOCK_PT[1] * PT_MM, 2),
    width=round((_BLOCK_PT[2] - _BLOCK_PT[0]) * PT_MM, 2),
    height=round((_BLOCK_PT[3] - _BLOCK_PT[1]) * PT_MM, 2),
)


@dataclass(frozen=True)
class Layout:
    """One proposal: a scale per design plus where each one goes."""

    plan_scale: int
    profile_scale: int
    arrangement: str
    profile: Placement
    plan: Placement
    mjerilo: str
    note: str

    @property
    def scalemodes(self):
        """(profile, plan) as cSurvey `_preview.*` scalemode indices."""
        return SCALEMODE[self.profile_scale], SCALEMODE[self.plan_scale]

    @property
    def key(self):
        """What makes two proposals distinct in the operator's menu."""
        return (self.profile_scale, self.plan_scale, self.arrangement)


# --- the free area -------------------------------------------------------


@dataclass(frozen=True)
class _Free:
    """The one band the drawings may use: full page width, below the title block.

    The page also leaves a strip free to the right of the block, and an earlier
    version of this module would push a narrow pair up into it to buy a larger
    scale. The user rejected that sheet on sight, 2026-09-20 — half the page
    empty beside a column of drawing — so the strip stays unused and every
    drawing starts below the block. Nothing is ever placed left of the block
    either: only ~4 mm of page lives there.
    """

    left: float
    right: float
    top: float
    bottom: float
    gap: float

    @property
    def width(self):
        return self.right - self.left

    @property
    def height(self):
        return self.bottom - self.top


def _free_area(page, title_block, margin_mm, gap_mm):
    return _Free(
        left=margin_mm,
        right=page[0] - margin_mm,
        top=title_block.bottom + gap_mm,
        bottom=page[1] - margin_mm,
        gap=gap_mm,
    )


# --- placement -----------------------------------------------------------


def _size_mm(bbox, scale):
    """A bbox in metres at 1:<scale>, in millimetres on the page."""
    return bbox.width * 1000.0 / scale, bbox.height * 1000.0 / scale


def _centred(free, w, h, y):
    """Centre a w x h rectangle horizontally in the band, or None if it spills."""
    if w > free.width + _EPS or y + h > free.bottom + _EPS:
        return None
    return Placement(round(free.left + (free.width - w) / 2.0, 1), round(y, 1),
                     round(w, 1), round(h, 1))


def _arrange(arrangement, prof_mm, plan_mm, free):
    """Place both drawings in the band, or None when they do not fit.

    The profile's top edge is the top of the band either way: packed to the top,
    so the leftover page collects at the bottom of the sheet where it reads as
    margin rather than as a hole (user, 2026-09-20).
    """
    pw, ph = prof_mm
    lw, lh = plan_mm
    if arrangement == "vertical":
        profile = _centred(free, pw, ph, free.top)
        if profile is None:
            return None
        plan = _centred(free, lw, lh, free.top + ph + free.gap)
        if plan is None:
            return None
        return profile, plan
    total = pw + free.gap + lw
    if total > free.width + _EPS or free.top + max(ph, lh) > free.bottom + _EPS:
        return None
    x = free.left + (free.width - total) / 2.0
    return (Placement(round(x, 1), round(free.top, 1), round(pw, 1), round(ph, 1)),
            Placement(round(x + pw + free.gap, 1), round(free.top, 1),
                      round(lw, 1), round(lh, 1)))


def _waste(profile, plan):
    """Empty square millimetres inside the footprint the two drawings occupy."""
    footprint = ((max(profile.right, plan.right) - min(profile.x, plan.x))
                 * (max(profile.bottom, plan.bottom) - min(profile.y, plan.y)))
    return footprint - profile.width * profile.height - plan.width * plan.height


def mjerilo(profile_scale, plan_scale):
    """The Mjerilo cell of the sastavnica (4S), brief 3.4.

    Two scales go out bare, profile first: template v2's label reads
    "Mjerilo (profil/tlocrt)", so the cell no longer names them (2026-10-03).
    """
    if profile_scale == plan_scale:
        return "1:%d" % plan_scale
    return "1:%d/1:%d" % (profile_scale, plan_scale)


def _note(arrangement, profile_scale, plan_scale, profile, plan):
    """One line an operator reads in the console menu."""
    where = ("gore", "dolje") if arrangement == "vertical" else ("lijevo", "desno")
    return ("%s: profil 1:%d (%.0fx%.0f mm) %s, tlocrt 1:%d (%.0fx%.0f mm) %s"
            % (_HR[arrangement], profile_scale, profile.width, profile.height,
               where[0], plan_scale, plan.width, plan.height, where[1]))


def _no_fit_reason(plan, profile, free):
    pw, ph = _size_mm(profile, 500)
    lw, lh = _size_mm(plan, 500)
    return ("ni pri 1:500 ne stane na A4: profil %.0fx%.0f mm, tlocrt %.0fx%.0f mm, "
            "slobodno %.0fx%.0f mm" % (pw, ph, lw, lh, free.width, free.height))


# --- the chooser ---------------------------------------------------------


def choose_layout(plan, profile, *, page=A4_PORTRAIT_MM, title_block=TITLE_BLOCK_MM,
                  margin_mm=10.0, gap_mm=10.0, max_alternatives=3):
    """Return (best, ranked alternatives, reason_when_none).

    `best` is None only when nothing fits even at 1:500; `reason` is then one
    line naming the 1:500 sizes, and the caller falls back to cSurvey's own
    fit-to-page (`scalemode="0"`) with a warning.
    """
    for name, bbox in (("plan", plan), ("profile", profile)):
        if bbox.width <= 0 or bbox.height <= 0:
            raise ValueError("%s bbox must be positive, got %r" % (name, bbox))

    free = _free_area(page, title_block, margin_mm, gap_mm)

    # Vertical is the default arrangement (profile primary, on top). Side by
    # side only competes on equal terms when *both* drawings are tall and
    # narrow; even then vertical wins a tie, so it takes a real advantage —
    # a larger scale for one of the designs — to put them next to each other.
    both_tall = profile.aspect > TALL_ASPECT and plan.aspect > TALL_ASPECT
    # Drastically different bboxes -> the plan wants the larger scale, so that a
    # small plan does not get dragged down to the scale a long profile needs.
    drastic = profile.larger > DRASTIC_RATIO * plan.larger

    ranked = []
    for profile_scale in SCALES:
        prof_mm = _size_mm(profile, profile_scale)
        for plan_scale in SCALES:
            # One sheet, at most MAX_STEP rungs between the two scales.
            if abs(SCALES.index(profile_scale) - SCALES.index(plan_scale)) > MAX_STEP:
                continue
            plan_mm = _size_mm(plan, plan_scale)
            for arrangement in _ARRANGEMENTS:
                placed = _arrange(arrangement, prof_mm, plan_mm, free)
                if placed is None:
                    continue
                profile_at, plan_at = placed
                layout = Layout(
                    plan_scale=plan_scale,
                    profile_scale=profile_scale,
                    arrangement=arrangement,
                    profile=profile_at,
                    plan=plan_at,
                    mjerilo=mjerilo(profile_scale, plan_scale),
                    note=_note(arrangement, profile_scale, plan_scale,
                               profile_at, plan_at),
                )
                pi = SCALES.index(profile_scale)
                li = SCALES.index(plan_scale)
                ranked.append(((
                    pi + li,                                # largest scales first
                    0 if (not drastic or li < pi) else 1,   # plan promoted a step
                    pi,                                     # profile is the primary design
                    0 if (arrangement == "vertical" or both_tall) else 1,
                    round(_waste(profile_at, plan_at), 1),  # least empty page
                    _ARRANGEMENTS.index(arrangement),       # ties go to vertical
                ), layout))

    if not ranked:
        return None, [], _no_fit_reason(plan, profile, free)

    ranked.sort(key=lambda pair: pair[0])
    best = ranked[0][1]
    seen = {best.key}
    alternatives = []
    for _, layout in ranked[1:]:
        if layout.key in seen or _dominated(layout, ranked):
            continue
        seen.add(layout.key)
        alternatives.append(layout)
        if len(alternatives) >= max_alternatives:
            break
    # One scale for both designs is always on offer (user, 2026-12-01: cer-1p
    # got 1:400/1:500 and 1:500/1:400, never 1:500 for both). `_dominated`
    # drops it as a "downscale", so the best equal pair comes back right
    # after the suggestion, in place of the last alternative if the menu is full.
    if max_alternatives > 0 and not any(
            l.plan_scale == l.profile_scale for l in [best] + alternatives):
        same = next((l for _, l in ranked if l.plan_scale == l.profile_scale), None)
        if same is not None:
            alternatives = [same] + alternatives[:max_alternatives - 1]
    return best, alternatives, ""


def _dominated(layout, ranked):
    """True when another candidate in the same arrangement has both scales at
    least as large and one strictly larger — a pointless downscale that only
    clutters the operator's menu (user, 2026-09-20: "way too many options which
    do not make sense"). What survives is one entry per arrangement per real
    trade-off: equal scales vs. a promoted plan, stacked vs. side by side."""
    pi, li = SCALES.index(layout.profile_scale), SCALES.index(layout.plan_scale)
    for _, other in ranked:
        if other.arrangement != layout.arrangement:
            continue
        oi, ol = SCALES.index(other.profile_scale), SCALES.index(other.plan_scale)
        if oi <= pi and ol <= li and (oi, ol) != (pi, li):
            return True
    return False


# --- the console sketch --------------------------------------------------
#
# The menu's words ("okomito: profil 1:200 (102x59 mm) gore ...") do not show
# how full the sheet is; a picture does (user, 2026-09-24). Plain ASCII only:
# the operator console is cp852 and would mangle box-drawing characters.

SKETCH_COLS = 36          # page width in characters (1 char ~ 5.8 mm)
_CELL_ASPECT = 2.0        # a console cell is about twice as tall as it is wide


def _rect(grid, box, page, label):
    """Draw `box` (a Placement, mm) into `grid` as a +--+ outline with `label`."""
    rows, cols = len(grid), len(grid[0])
    sx, sy = cols / page[0], rows / page[1]
    c0 = max(0, min(cols - 1, int(box.x * sx)))
    r0 = max(0, min(rows - 1, int(box.y * sy)))
    c1 = max(c0 + 1, min(cols - 1, int(round(box.right * sx)) - 1))
    r1 = max(r0 + 1, min(rows - 1, int(round(box.bottom * sy)) - 1))
    for c in range(c0, c1 + 1):
        grid[r0][c] = grid[r1][c] = "-"
    for r in range(r0, r1 + 1):
        grid[r][c0] = grid[r][c1] = "|"
    for r, c in ((r0, c0), (r0, c1), (r1, c0), (r1, c1)):
        grid[r][c] = "+"
    inner = c1 - c0 - 1
    for text in label:
        if len(text) <= inner:
            break
    else:
        return
    if r1 - r0 < 2:
        return
    row = (r0 + r1) // 2
    start = c0 + 1 + (inner - len(text)) // 2
    for i, ch in enumerate(text):
        grid[row][start + i] = ch


def sketch(layout, page=A4_PORTRAIT_MM, title_block=TITLE_BLOCK_MM,
           cols=SKETCH_COLS):
    """The A4 sheet of one layout as lines of ASCII: sastavnica, profile, plan.

    Each label is the longest of its variants that fits its box, so a small
    drawing still says which one it is.
    """
    rows = max(8, int(round(cols * page[1] / page[0] / _CELL_ASPECT)))
    grid = [[" "] * cols for _ in range(rows)]
    _rect(grid, title_block, page, ("sastavnica", "sast.", "S"))
    _rect(grid, layout.profile, page,
          ("profil 1:%d" % layout.profile_scale, "profil", "prof", "P"))
    _rect(grid, layout.plan, page,
          ("tlocrt 1:%d" % layout.plan_scale, "tlocrt", "tlo", "T"))
    edge = "+" + "-" * cols + "+"
    return [edge] + ["|" + "".join(r) + "|" for r in grid] + [edge]


def sketch_row(layouts, headings, gap=3, cols=SKETCH_COLS):
    """Several sheets side by side, each under its heading, as lines."""
    sheets = [sketch(l, cols=cols) for l in layouts]
    width = cols + 2
    lines = [(" " * gap).join(h[:width].ljust(width) for h in headings)]
    for parts in zip(*sheets):
        lines.append((" " * gap).join(parts))
    return [l.rstrip() for l in lines]


# --- tiny CLI ------------------------------------------------------------


def _describe(layout):
    return "%s  |  %s" % (layout.mjerilo, layout.note)


def main(argv):
    if len(argv) != 4:
        print("python nacrt_layout.py <plan_w> <plan_h> <profile_w> <profile_h>   (metri)")
        return 2
    try:
        plan_w, plan_h, prof_w, prof_h = (float(a.replace(",", ".")) for a in argv)
    except ValueError:
        print("ERROR: sve cetiri mjere moraju biti brojevi (metri).")
        return 2

    best, alternatives, reason = choose_layout(BBox(plan_w, plan_h),
                                               BBox(prof_w, prof_h))

    print("Tlocrt %.1f x %.1f m, profil %.1f x %.1f m  -  A4 portret, sastavnica gore lijevo"
          % (plan_w, plan_h, prof_w, prof_h))
    if best is None:
        print("  %s" % reason)
        print("  -> cSurvey fit-to-page (scalemode=0), mjerilo upisi rucno.")
        return 1

    print()
    print("  1) %s   <- prijedlog" % _describe(best))
    for i, layout in enumerate(alternatives, 2):
        print("  %d) %s" % (i, _describe(layout)))
    print()
    everything = [best] + list(alternatives)
    for line in sketch_row(everything, ["%d)" % i for i in range(1, len(everything) + 1)]):
        print("  " + line)
    print()
    print("  mjerilo: %s   scalemode: profil=%d tlocrt=%d"
          % ((best.mjerilo,) + best.scalemodes))
    print("  profil  x=%.1f y=%.1f  %.1f x %.1f mm"
          % (best.profile.x, best.profile.y, best.profile.width, best.profile.height))
    print("  tlocrt  x=%.1f y=%.1f  %.1f x %.1f mm"
          % (best.plan.x, best.plan.y, best.plan.width, best.plan.height))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
