# TDX → cSurvey processing protocol (closing report of the symbol-mapping brief)

**Status: OPERATIONAL** — brief [tdx-symbol-mapping-brief.md](../projects/0002-tdx-symbol-mapping/brief.md) closed 2026-07-26 with user sign-off after full acceptance on real surveys (`ponor_rupa_babi_pod_kucu`, `rupe_preko_vertikale`; runs in [projects/0002-tdx-symbol-mapping/runs/](../projects/0002-tdx-symbol-mapping/runs)).

## What was built

| Piece | File | Role |
|---|---|---|
| Inspector | `production/tools/inspect_survey.py` | read-only stats/diff report for any `.csz`/`.csx` (Stage 0) |
| Pre-processor | `production/tools/preprocess_tdx_csx.py` | rewrites a raw TDX export so symbols survive the import (renames, label conversions, stroke reversal, orientation) |
| Mapping config | `production/tools/tdx-mapping.json` | **the user-owned mapping**: per-symbol `to`/`label`/`leave` + `reverse`/`orientation`, generic subtype/`-area` stripping, and `postimport` switches |
| Mapping workbench | `production/tools/make_signs_catalog.py` → `tdx-mapping-workbench.html` + `cs-targets.html` | visual editor: every TDX tool (icons rendered from TopoDroid's own symbol files, all 9 sets + system tools) → numbered cSurvey targets; exports the json |
| Post-import fixer | `production/tools/fix_imported_linetypes.py` | fixes what import cannot express: spline linetypes (decoration rendering), non-standard water brush, per-sign/label sizes |
| Wall merge + orientation | `production/tools/wall_orient.py` | called by the post-import fixer: merges a fresh import's wall strokes into one cave border, and in merged borders reverses the strokes that run against the rest and orders the sequences, deciding the cave's side from the survey (project 0006) |
| Operator kit | **retired 2026-10-22** — the dashboard (`SurveyScraper5.bat`) runs every KORAK; `prod/build_csx_kit.py` still defines the tool list the prod bundle carries as `csx-alati/` | was the drag-and-drop surface: the three numbered launchers plus the KORAK 9 rescue, the Croatian guide, and the Python tools they drive, generated and published together (v1.2, 2026-09-20) |
| Cave selector | `production/tools/sb_select.py` | resolves the Redni broj an operator types into that cave's `SB_<broj>_…` intake leaf; behind `--sb` on the pre-processor, the post-import fixer, the zip recovery, the finisher and the driver |
| Magnetic declination | `production/tools/declination.py` | optional, per cave: the nacrt in geographic north (Ng) – cSurvey's own session declination from the offline WMM model, applied at the end of KORAK 2 and recalculated so the sketch turns with the centerline (project 0008) |
| Nacrt finishing | `production/tools/nacrt_finish.py` · `csurvey_headless.ps1` · `csurvey_driver.py` (+ `nacrt_layout.py`, `nacrt_finish_compass.xml`) | KORAK 3: the XML finisher, and the headless cSurvey driver that recalculates, prints both designs to PDF and reads the speleometrics (project 0004) |
| Signs pack | `production/tools/signs-pack/*.svg` | 8 glyphs for mapped-but-artwork-less signs; installed into `C:\csurvey64\Objects\Cliparts\Signs\` |
| Knowledge | [tdx-symbol-matrix.md](tdx-symbol-matrix.md) | run-verified symbol matrix (mapping + glyph coverage + remediation decisions) |

## Key findings (details in the matrix and RUNLOGs)

- Conversion is name-driven and *fixed*: 13 line targets, 6 area targets, points via `SignEnum` (name minus dashes); unknown names degrade silently and irrecoverably (original name discarded).
- Rendering has its own gates: signs need a gallery SVG (X-box otherwise); line decorations need splines — cSurvey stamps decorations per polyline segment without accumulating distance ([cClipartOnPath.vb:88-99](../../../../cSurvey/cSurveyPC/cClipartOnPath.vb#L88)), so dense TopoDroid polylines render plain (upstream fix candidate; worked around post-import).
- `water-flow`-named points get a built-in +90° orientation tweak at import; sizes with TDX scale 0 are not applied — both handled via config.
- Winding of a whole wall item is irrelevant to fill rendering, but the strokes **inside one merged item** must agree: the fill joins each sequence's end to the next one's start, and every cSurvey Merge (`ReorderSequences`, `cPoints.vb:1084-1145`) reverses strokes by endpoint proximity — a coin flip at an entrance mouth. KORAK 2 now does the merge itself and repairs hand-merged items ([project 0006](../projects/0006-wall-orientation/brief.md)); orienting strokes before a cSurvey merge would not survive it.

## Where the kit lives

> **Retired from the Drive 2026-10-22.** Operators now double-click
> `SurveyScraper5.bat` and run every KORAK (0–4 and 9) from the dashboard's 3N
> page; the next publish moves the `csurvey_*` files and `csurvey_alati\` into
> `_arhiva\`. `build_csx_kit.py --publish` refuses; `--publish-to DIR` still
> builds a private drag-and-drop copy. The steps below are unchanged — the
> buttons run the same tools — and this section describes the kit as it was.
> Why: [design-decisions](../../../docs/design-decisions.md#the-dashboard-on-the-drive-one-launcher-every-bat-retired-2026-10-22).

**`<LOCAL_DRIVE_ROOT>\!!!Digitalizacija\SurveyScraper5\`** — the prod folder,
beside the `cavedossier_*` launchers, so everything an operator double-clicks is
in one place:

```
!!!Digitalizacija\
    SurveyScraper5\
        cavedossier_*_v1.4.bat          the OSZ / photo / sastavnica commands
        csurvey_0_PROCITAJ_ME.txt       the operator guide (Croatian)
        csurvey_1_pripremi_csx.bat      KORAK 1 — raw phone csx → import-ready _prep
        csurvey_2_dovrsi_uvoz.bat       KORAK 2 — after cSurvey "Save As" → _postp
        csurvey_3_dovrsi_nacrt.bat      KORAK 3 — corrected _postp → SB_<broj>_nacrt.pdf
        csurvey_9_oporavi_iz_zipa.bat   KORAK 9 — rescue, only when a csx is broken
        csurvey_alati\                  the Python tools the .bat files drive
    !Za digitalizirat\SB_<broj>_<Ime>\  the surveys themselves
```

Published with `python prod\build_csx_kit.py --publish` (staging only without
the flag; `--publish-to DIR` for anywhere else). This is kit **v1.0**, 2026-09-20
— it replaces the copies that used to sit in `G:\My Drive\Share\TDX` (a folder
the user has since deleted), each of which hardcoded one developer's `TOOLS=`
path and was therefore inert on every other machine.

Four properties of the layout, each a user decision of 2026-09-20:

- **The filename digit is the running order.** Named after the tools
  (`fix_`, `preprocess_`, `recover_`) they sorted alphabetically into the wrong
  order; the digit makes the folder listing read as the workflow. The Croatian
  KORAK numbers in the launchers, the guide and this document are the same
  numbers. The order is **1 → 2 → 3**; the zip rescue carries **9** because it
  is a repair and not a step (user, 2026-09-20, settling the clash between it
  and the finisher — both were "KORAK 3"), so it sorts to the bottom of the
  folder listing and sits at the bottom of the guide.
- **Operator-facing text is Croatian**: `csurvey_0_PROCITAJ_ME.txt` with real
  diacritics (UTF-8 BOM), the `.bat` consoles without them — a cp852 console
  cannot print them. Both are enforced at build time.
- **A double-click asks which caves to process** — Redni broj (SB) from the
  workbook, several at a time, `SVE` for everything, Enter to cancel. It resolves
  each number to that cave's `SB_<broj>_…` leaf under `..\!Za digitalizirat`
  (zero-padding and nesting tolerated; [`tools/sb_select.py`](tools/sb_select.py),
  `--sb` on all three tools). Sweeping the whole intake tree was the old default
  and is now something you ask for by name. Dragging files onto a launcher still
  works and skips the prompt.
- **KORAK 2 then asks *which file***, because a cave folder holds the phone
  export, the `_prep` and whatever came out of Save As. It lists the `.csz`/`.csx`
  it found (its own `_postp` outputs excluded) and annotates each with whether
  cSurvey has saved it yet — `<csurvey id>` carries a GUID only after a cSurvey
  save, which an empty sketch's layer check cannot tell. One candidate is used
  without asking, and named.
- **The two kits share a folder and never collide**: `build_prod.py` publishes
  `cavedossier_*` and sweeps only its own `cavedossier_*_v<X>.bat` / `v<X>\` into
  `_arhiva\`, so `csurvey_*` files survive its publishes untouched. Sharing the
  folder is also what lets **KORAK 3 finish**: its last step is
  `cavedossier nacrt`, a prod-bundle command and not a kit tool, so the launcher
  looks beside itself for `cavedossier_nacrt_v*.bat` (newest by name) and says so
  plainly, with the PDFs already delivered, when it is not published there.

**`csurvey_alati\` is a published copy.** Edit the tools and `tdx-mapping.json`
in [`production/tools/`](tools/) and re-publish; never edit the Drive copy.

## The standing protocol (routine survey)

> **Non-technical operator?** The step-by-step, jargon-free version lives beside the launchers as **`csurvey_0_PROCITAJ_ME.txt`**, in Croatian. It explains drag-and-drop, the SB-number prompt, the `_prep`/`_postp` name endings, and what each black-window message means. The rule in one line: **import the `_prep` file → draw in the `_postp` file.**

1. **Phone:** draw in TopoDroid preferring green-verdict tools (see workbench); export **one** csx (it contains both plan and profile) into that cave's folder under `!!!Digitalizacija\!Za digitalizirat\SB_<broj>_<Ime>\` (anywhere else works too — then drag the file onto the launcher instead of double-clicking it). **Also export the project ZIP archive every time** (Survey window → menu → Archive) — since TopoDroid 6.4.99 the zip is the durable artifact: it always carries the full sketch and survives app-version churn (see the rescue step below).

   **Rescue (KORAK 9), if the csx is missing/0-byte or the sketch vanished (TopoDroid ≥6.4.98 bugs):** regenerate the csx from the project zip — on the dashboard's 3N page, *Popravak › Oporavi .csx iz TopoDroid zipa* with the cave's zip (until 2026-10-22: `csurvey_9_oporavi_iz_zipa.bat`); equivalently `python stages\3N-nacrt\production\tools\tdx_zip_to_csx.py <zip|folder> [--sb 811 908]`. It writes `<survey>_recovered.csx` **and already runs KORAK 1** (`<survey>_recovered_prep.csx` → continue at step 3). Background + validation: [projects/0003-tdx-zip-recovery](../projects/0003-tdx-zip-recovery/brief.md). Export-bundle zips (csx/dxf/csv collections) are not project archives and are skipped.
2. **Pre-process (KORAK 1):** double-click **`csurvey_1_pripremi_csx.bat`** and type the Redni broj of
   each cave to prepare (`811 908`, or `SVE` for the whole intake tree); `_prep` outputs and post-import
   saves are skipped automatically. Or drag specific `.csx` files onto it. Terminal equivalent (takes
   files, or a folder with or without `--sb`):
   `python stages\3N-nacrt\production\tools\preprocess_tdx_csx.py "<...>\!Za digitalizirat" --sb 811`
   → `<survey>_prep.csx` + a report; read the ⚠ warnings (they list what will degrade).
3. **Import:** open `<survey>_prep.csx` in cSurvey (fix-up chain + therion calculation run automatically), check the import — **no need to merge the walls (Merge) or turn strokes (*Revert sequence*)**, KORAK 2 does both — then **Save As** your working file (either save type — `.csz` or `.csx` — is fine).
4. **Post-fix (KORAK 2; do it right after Save As, *before* you start mapping — else lines stay straight):**
   double-click **`csurvey_2_dovrsi_uvoz.bat`**, give it the Redni broj, and pick the saved file from
   the menu (one candidate is taken as-is); or drag the file onto it (accepts `.csz` **or** `.csx`,
   one or more files); or
   `python stages\3N-nacrt\production\tools\fix_imported_linetypes.py <saved>.csz`
   / `… "<...>\!Za digitalizirat" --sb 1103`
   → `<saved>_postp.<same ext>`; **open that one and do all mapping in it** — it is the finished import (decorated lines, sizes, water brush). This is what flips imported slope/gradient/etc. lines from *Line style: Straight line* (decorations hidden) to *Splines* so their graphics render; cSurvey stamps decorations per straight segment and only spline lines take the curve branch. Skipping this step is why decorated lines show up plain. It also **merges and fixes the walls** (`postimport.wall_merge` / `wall_orientation` / `wall_reorder`): on a fresh import every open cave-wall stroke the survey can see goes into one cave border per design, each turned to the right side and chained for the shortest fill joins; strokes the survey cannot see (a surface line drawn with the wall pen) stay as drawn. Where the operator already merged walls, it does not merge again but reverses the strokes that run against the rest of their border and puts its sequences in chain order. The cave's side comes from the survey (legs, and splays up to the first wall they cross). The console prints `zidovi: spojeno …` / `okrenuto …`, and `provjeri rucno` where a change would make the fill worse — then the operator decides. Check the fill in the `_postp`. It also **shrinks the entrance sign to size 1** (`signsize="1"`, *VerySmall*) wherever the csx carries it: cSurvey's import leaves it at size 1 in the profile but size 2 in the plan, where it draws too big — after this step both designs carry the same, small marker. (One value, `postimport.sign_sizes.entrance` in `tdx-mapping.json`, alongside the other per-sign sizes.) It also **places the cross-sections**: cSurvey leaves a TopoDroid section's drawing on the plan origin (around the first station); KORAK 2 moves each drawing with its section sign beside its cut and turns the drawn cut line into cSurvey's own section marker on the shot (`presjeci premjesteni …` / `oznaka presjeka u tlocrtu …`; details in [tools/README](tools/README.md#cross-sections-korak-2-xsectionspy)). To move a section afterwards, drag its sign – the drawing follows. The fixer **blocks** (with instructions) if you hand it a not-yet-imported file, and is safe to re-run. **Last, the declination** (project 0008): when the cave's `deklinacija-objekt.json` is on (dashboard 3N › *Deklinacija*, off by default), the `_postp` is switched to geographic north and recalculated in cSurvey, so the sketch you then correct is already turned (`deklinacija 4.65° … nacrt u geografskom sjeveru (Ng)`). Without cSurvey it says to press F9 in cSurvey first. Ticked after KORAK 2? The page's *Primijeni na _postp* does the same to the existing file; then redo KORAK 3.
5. **Finish the nacrt (KORAK 3):** correct the sketch in the `_postp` file and save it, then
   double-click **`csurvey_3_dovrsi_nacrt.bat`** and give it the Redni broj — it runs the three
   steps below in order and leaves the finished Nacrt in the cave's leaf. (Drag the corrected `_postp`
   file onto the icon instead and it runs unattended, taking the proposed scale and arrangement.)
   The terminal equivalents, which are also what the launcher calls:
   - `python stagesN-nacrt\production	ools
acrt_finish.py <saved>_postp.csx`
     → `<saved>_postp_resolved.csx` + a `.layout.json` sidecar: entrance flagged, Dislivello quota, scale
     bar, north arrow, A4 print options at a scale chosen per design. Pure XML, no cSurvey. It
     prints the scale/arrangement menu and takes Enter for the proposal (`--yes` skips the menu,
     `--layout N` picks an entry, `--sb <broj>` finds the file from the intake root).
   - `python stagesN-nacrt\production	ools\csurvey_driver.py finish <saved>_postp_resolved.csx -o <cave folder>`
     → `<name>_plan.pdf`, `<name>_profile.pdf` and `<name>_dimenzije.json`, printed headlessly out
     of the installed cSurvey (reflection, no dialog). **This is the only step that needs cSurvey
     installed**: without it the call raises one readable line and the launcher stops cleanly with
     the manual recipe — open `_postp_resolved` in cSurvey, File › Print, plan and profile separately,
     Microsoft Print to PDF. The print settings are already in the file; changing them breaks the
     scale.
   - `cavedossier nacrt <broj>` → **`SB_<broj>_nacrt.pdf`** in the cave's intake leaf: both
     drawings composed onto the 4S sastavnica page at true scale. This one is a **prod-bundle**
     command, not a kit tool — the launcher calls the `cavedossier_nacrt_v<X>.bat` published in
     the same Drive folder.

   Validated end to end on SB 1103 (2026-09-20): a 5 m scale bar measures 50.00 mm at 1:100 on the
   delivered sheet. Background, rules and every decision: [projects/0004-nacrt-finishing](../projects/0004-nacrt-finishing/brief.md).
6. **Optional:** `inspect_survey.py --json` snapshots before/after any step for diffable ground truth (protocol: [pipeline-a-instrumented-run.md](methods/instrumented-run.md)).

**Tuning the mapping:** edit `stages\3N-nacrt\production\tools\tdx-mapping.json` directly, or visually — `python stages\3N-nacrt\production\tools\make_signs_catalog.py`, open `tdx-mapping-workbench.html` (+ `cs-targets.html` side by side), type target numbers (`105 r`, `12 o90`, `label:!`, `leave`), export, replace the json. Sizes/water/splines live in the json's `postimport` section. Re-run the protocol steps after changes, and `python prod\build_csx_kit.py --publish` to push the new mapping into `csurvey_alati\`.

## Known limits

- Deliberate `user` tools are unmappable by design (X-box/plain line/plain soil) — prefer named tools on the phone.
- Designer-only cSurvey tools (presumed line variants, faults, concretion, "Acqua (non standard)"… — listed at the bottom of `cs-targets.html`) are unreachable at import; the post-import fixer covers water, others need manual re-typing or a future generalized re-typer.
- After a cSurvey upgrade, re-copy the signs pack (install dir may be overwritten) and re-scan (`make_signs_catalog.py`).
- Upstream fix candidates (parked behind the DevExpress build): accumulate decoration distance across segments; spline linetype in `ConvertItem`; preserve the therion name on unmapped items; new enum members (real water-drip, danger, ±).
