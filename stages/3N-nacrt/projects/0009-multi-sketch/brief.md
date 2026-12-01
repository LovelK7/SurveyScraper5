# Task brief: multi-sketch surveys (several TopoDroid sketches of one cave → one nacrt)

- **ID:** 0009-multi-sketch
- **Status:** `research` – planning session 2026-12-01: the manual-merge failure is diagnosed
  ([§3](#3-why-the-manual-merge-put-the-sketch-on-station-1)), a design is proposed
  ([§4](#4-proposed-design)), five questions wait for the user ([§5](#5-open-questions-for-the-user)).
  Nothing is built.
- **Owner:** both
- **Opened:** 2026-12-01 · **Closed:** —
- **Read first:** [CLAUDE.md](../../../../CLAUDE.md), [3N README](../../README.md),
  [topodroid-import.md](../../reference/topodroid/topodroid-import.md) (flow 2, the csx merge),
  [topodroid-zip-and-csx-format.md](../../reference/topodroid/topodroid-zip-and-csx-format.md)
- **Example:** SB 357 Izvaljena jama – `!Za digitalizirat/SB_357_Izvaljena jama_N.Malbašić/`

> Self-contained: a fresh session can pick this up cold.

## Contents

1. [Problem](#1-problem)
2. [Context — verified facts](#2-context--verified-facts)
3. [Why the manual merge put the sketch on station 1](#3-why-the-manual-merge-put-the-sketch-on-station-1)
4. [Proposed design](#4-proposed-design)
5. [Open questions for the user](#5-open-questions-for-the-user)
6. [Risks and what T1 must prove](#6-risks-and-what-t1-must-prove)
7. [Tasks T1…T8](#7-tasks-t1t8)
8. [Definition of done](#8-definition-of-done)

---

## 1. Problem

TopoDroid lets the surveyor draw as many sketches (plots) of one survey as is useful, so that parts
of the cave that lie over each other in plan do not get drawn on top of each other. All sketches
share the same shots and splays; each has its own lines, areas and symbols. The 3N pipeline handles
exactly one sketch per survey today.

Wanted: the pipeline takes every sketch of a survey, fits them together correctly, keeps each as its
own branch, and on the nacrt draws the plan sketches apart (cSurvey *Translations*) at one common
scale. Whether the profile is also drawn apart is the operator's choice per cave; for Izvaljena jama
the profile is one drawing.

## 2. Context — verified facts

Checked 2026-12-01 on the three files in the SB 357 leaf.

- **TopoDroid exports one `.csx` per plot pair**: `izvaljena_jama-1p.csx`, `izvaljena_jama-2p.csx`.
  Each holds the plan sketch `<n>p` *and* the profile sketch `<n>s`.
- **Every export carries the full, identical shot list.** Both files: 61 segments, 3 legs
  (0→1, 1→2, 2→3), 58 splays, same values.
- **Each export has its own origin, and its sketch coordinates are relative to it.** `-1p` has
  `origin="1"`, `-2p` has `origin="3"`. Station 3 sits at **(+0.23, +2.62) m** in the frame of `-1p`
  (plan, y towards south) and 4.34 m above station 1.
- **Each export names its branch after the plot**: `-2p` has `<branch name="2">` and
  `cave="IZVALJENA_JAMA" branch="2"` on every segment and item.
- **Both exports contain a profile drawing** (9 items each, different content: `-2p` has labels,
  walls, a continuation). So "one profile" means the two profile sketches laid into one frame with
  no gap – not that one of them is dropped.
- **The raw `-1p` export no longer exists in the leaf.** `izvaljena_jama-1p.csx` is version 1.14
  with `creat_postprocessed="1"`: cSurvey saved over it. `-2p` is still the raw export.
- **Translations in cSurvey are per cave/branch** (`<caveinfo>/<branch>/<translations><plan x y/>
  <profile x y/>`), added up cave + branch (cDesign.vb:749-811). They move the items of that
  branch and the centerline of that branch, in print/export only, not on the design canvas
  (cLayer.vb:428). The print options carry `drawtranslation` and
  `<translationsoptions drawtranslationsline draworiginalposition>` (cOptions.vb:1131-1133, 1259).
- **A shot belongs to one branch.** A shot cannot be drawn in two translated sketches without
  being duplicated, and a duplicate would be counted twice in Duljina.

## 3. Why the manual merge put the sketch on station 1

The dialog settings in the user's attempt: *Import data* on, *Find existing shots: by shot data*,
**Import existing shots off**, *Warping mode: Automatic*, *Import all as new cave/branch* on.

In `pSurveyImportcSurvey` the sketch is placed by one of two mechanisms, and with those settings
neither runs:

1. **Warp** (cSurvey/cSurveyPC/frmMain2.vb:12341-12353) loops over the map `oDuplicatedSegments`
   (imported shot → existing shot). For a shot that already exists, the map entry is written at
   :12253, which is **inside** `If chkcSurveyImportDuplicates.Checked` (:12144-12254). With
   *Import existing shots* off, and every shot of the second export being an existing shot, the map
   stays empty and nothing is warped.
2. **Translate** (:12319-12329) is computed only when the mode is *Automatic* **and nothing is
   bound to the centerline**, or when the mode is the translate-only one. The TopoDroid fix-up
   binds every item, so *Automatic* skips it.

The items are then created at their raw coordinates (:12405). Those are relative to station 3, the
target's origin is station 1, so the sketch lands around station 1.

Confirmed in the data: in `izvaljena_jama-1p_backup.csx` the nine imported plan items span
x −4.97…3.94, y −3.24…5.14, which is exactly their span in the raw `-2p`. The shift they needed is
(+0.23, +2.62).

Inferred, not run: with an empty map `ReplaceIDItem` (:12401) leaves the imported points bound to
shot ids that do not exist in the target, so those items would also not follow a later recalc.

**Manual settings that should work** (derived from the code; not yet tried in the GUI):

- tick **Import existing shots** and untick **Overwrite duplicates** (left ticked, it moves every
  existing shot into the imported branch, :12205); keep *Automatic*. The map fills, plan and
  profile are warped from the import frame into the target frame, and the bindings are remapped.
- untick *Import all as new cave/branch*, or the sketch lands in `<file name>\IZVALJENA_JAMA\2`.

The reference doc said skipped duplicates are "still id-mapped"; corrected 2026-12-01.

## 4. Proposed design

**Merge before cSurvey, in KORAK 1, on the raw exports.** The cSurvey merge dialog is not used.

The dialog exists for the general case (different shots, repeat trips). Here every export has the
same shots and differs only in its origin, so fitting a sketch is a rigid shift by the position of
its origin station. That is a small XML operation, while the dialog's logic is ~740 lines bound to
the form with no headless entry (topodroid-end-to-end-trace.md, "Case 2").

| Step | What changes |
|---|---|
| **KORAK 1** `preprocess_tdx_csx.py` | Finds the sibling exports of one survey in the leaf (`<name>-<n>p.csx`, same shot list). Writes **one** `<name>_prep.csx`: the shots once, every sketch's plan and profile items shifted into the main export's frame, each item keeping `branch="<n>"`, a `<branch>` per sketch in `<caveinfo>`. A survey with one export behaves as today. |
| cSurvey open + Save As | Unchanged, once. |
| **KORAK 2** `fix_imported_linetypes.py` | The wall merge (`wall_orient.py`) makes one cave border per design **per branch**, never across sketches. Cross-sections, themes and the rest run per item as today. |
| cSurvey sketch correction | Unchanged. The sketches overlap on the canvas (translations are print-only); the branch filter shows one at a time. |
| **KORAK 3a** `nacrt_finish.py` | Asks per design whether the sketches are drawn apart (default: plan yes, profile no). Computes the branch translations so the drawn sketches clear each other by a fixed gap, writes them and the print options, and feeds the translated extents to the layout menu. One scale for the whole page. |
| KORAK 3b / 3c / 4 | Unchanged; the dimensions must come out the same as for a single sketch, since no shot is duplicated. |

**The per-cave choice** (apart or together, per design, and which export is the main one) is saved
in the cave's leaf like the other per-cave files (`skice-objekt.json`) and edited on a dashboard
3N sub-page, with the CLI prompt as the terminal form.

**Shots and branches.** To have the stations and splays of a separated sketch travel with it, the
shots it covers must be in its branch. Proposed rule: a station belongs to the sketch whose wall
outline contains it (nearest outline when none does), splays follow their station, a leg follows
its `from` station, the main sketch takes what is left. cSurvey can draw the link line between the
original and the translated position (`drawtranslationsline`).

## 5. Open questions for the user

1. **Where the merge happens** – KORAK 1 in Python (proposed), or keep cSurvey's dialog as a manual
   step with documented settings?
2. **Centerline in a separated sketch** – shots assigned to the sketch that contains them
   (proposed), or the separated sketch drawn without stations as in the print preview of the attempt?
3. **Direction and gap of the separation** – proposed: KORAK 3a picks the direction that fits the
   page best and a fixed gap, and the layout sheet offers the alternatives. Is the link line between
   the two positions wanted on the nacrt?
4. **Branch names** – TopoDroid's plot names (`1`, `2`), or names typed by the operator (`ulaz`,
   `dno`) on the dashboard? Do the names appear on the nacrt?
5. **The raw `-1p` of Izvaljena jama** – please export it again from TopoDroid into the leaf (or
   send the TopoDroid zip). T1 needs both raw exports.

## 6. Risks and what T1 must prove

- **Profile offset.** The plan shift is plain shot geometry. The extended-profile shift depends on
  TopoDroid's extend directions and must be shown to match cSurvey's own profile coordinates. If it
  cannot be computed reliably, take both offsets from a headless cSurvey calculation of the main
  export (`csurvey_driver.py`).
- **Does cSurvey's TopoDroid converter keep the item's `branch`?** If `ConvertItem` drops it, KORAK 2
  sets the branch instead (the items can be told apart by a marker KORAK 1 leaves).
- **Declination and loop closure in TopoDroid.** A sketch drawn over TopoDroid's compensated or
  declination-turned centerline is shifted by slightly more than raw shot geometry gives. All 55
  corpus files have declination 0; loops need a look.
- **The binding after the shift.** cSurvey binds each point to the nearest shot. Where sketches lie
  over each other in plan, a point can bind to a shot of the other sketch; it still warps, but check
  on Izvaljena that a recalc (declination on) keeps both sketches in place.
- **Tools that read "the" cave border**: `entrance_dims.py`, `nacrt_layout.py`, the 4S compose ink
  box and `xsections.py` assume one outline per design.
- **Exports that are not siblings.** Two exports with different shot lists (a repeat trip) are a
  different problem; KORAK 1 must refuse to merge them and say so.

## 7. Tasks T1…T8

Each task is written to be picked up by a fresh session with this brief open.

- **T1 – spike: merged prep file by hand, through cSurvey.** Script in `findings/` that merges the
  two raw Izvaljena exports as in §4 (plan and profile shifted, branches kept). Open in cSurvey,
  save, and check: the second plan sketch sits on station 3 and its walls meet the splays of
  station 3; the profile sketches join; items carry their branch after import; a headless recalc
  keeps both in place. Record the offsets from shot math against cSurvey's calculated station
  positions (plan and profile). Needs question 5. **Gate for everything below.**
- **T2 – sibling detection and selection.** `sb_select.py` groups `<name>-<n>p.csx` exports with
  equal shot lists into one survey and picks the main one; mixed or unequal sets are refused with a
  clear message. Tests on synthetic exports.
- **T3 – KORAK 1 merge.** `preprocess_tdx_csx.py` (new module `multi_sketch.py`) writes the single
  `_prep.csx`; the symbol mapping runs on every sketch. Tests: offsets, branch tags, one-export
  survey byte-identical to today.
- **T4 – shots into branches.** The containment rule of §4 (or the outcome of question 2), in
  KORAK 2 after the wall merge, since it needs the merged outline. Tests + Izvaljena.
- **T5 – KORAK 2 per branch.** `wall_orient.py` merges and orients per branch; check
  `xsections.py`, `theme_apply.py`, `entrance_dims.py` on a two-sketch file.
- **T6 – KORAK 3a separation.** `skice-objekt.json`, the prompt, branch translations, print
  options, translated extents in `nacrt_layout.py` and `--layouts-json`; 3b prints, 3c composes.
  `_dimenzije.json` equal to the single-sketch values.
- **T7 – dashboard.** 3N sub-page: the sketches found, main sketch, apart/together per design,
  names; workflow staleness when the choice changes after 3a.
- **T8 – docs and close-out.** Protocol, 3N README, `docs/commands.md`, decision record,
  the import reference (headless-relevant findings of §3), then `/publish`.

## 8. Definition of done

- SB 357 runs KORAK 1 → 3c from its two raw exports with no cSurvey merge dialog and gives a nacrt
  with two plan sketches apart at one scale and one joined profile.
- Duljina, Dubina and the entrance size equal the values of the same survey processed from one
  export.
- A survey with a single export produces the same files as before.
- A second real multi-sketch cave has gone through, and the operator procedure is in the protocol.
