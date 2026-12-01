# projects/ — the dev loop, one folder per work item

Each project folder is the **complete, permanent record** of one piece of work — from "here's a
problem" to "here's what shipped". This is where R&D happens; see [README.md](../README.md) for
how projects promote their outputs into `production/`, `reference/`, and `decisions/`.

## Anatomy of a project folder

```
NNNN-slug/
├── brief.md        the living spec — problem, approach, definition of done, status
├── log.md          implementation log — dated entries, each with a Result (the "how successfully")
├── runs/           instrumented runs (dated subdirs; RUNLOG.md + inspector JSON tracked, surveys gitignored)
└── findings/       experiment scripts and their outputs, matrices, anything R&D produced but not yet promoted
```

`runs/` and `findings/` are optional — add them when the work needs them.

## Lifecycle (a brief's `status`)

`draft → research → proposal → validation → closed`  (or `parked`)

Read a brief's header and you know where it stands. States map to the dev loop: state the problem
(`draft`) → research (`research`) → propose & iterate with the user (`proposal`) → validate on real
data (`validation`) → promote outputs and close (`closed`).

## Starting a new project

1. Pick the next free number: `NNNN` zero-padded, `slug` kebab-case (e.g. `0003-headless-driver`).
2. Copy `_templates/` → `NNNN-slug/` and fill in `brief.md` (status `draft`).
3. Add a row to the board below.
4. Work the loop; log as you go; on close, fill the brief's **Outputs** section and flip status to `closed`.

## Board

| ID | Project | Status | Brief | Latest |
|---|---|---|---|---|
| 0001 | Stage-0 survey inspector | ✅ closed | [brief](0001-stage0-inspector/brief.md) | `inspect_survey.py` built + verified against the 9-file corpus and the first real TopoDroid export; promoted to `production/tools/`. |
| 0002 | TDX → cSurvey symbol mapping | ✅ closed | [brief](0002-tdx-symbol-mapping/brief.md) | Full pipeline (mapping json → pre-process → import → post-fix) accepted on real surveys 2026-07-26; promoted to `production/` + the symbol matrix. |
| 0003 | TDX 6.4.99 export recovery (zip→csx) | ✅ closed | [brief](0003-tdx-zip-recovery/brief.md) | Root cause pinned (tdr format change 604088–604098 + silent version gate at DrawingIO.java:750); recovered surveys imported successfully in cSurvey 2026-08-16; promoted to `production/tools/` (`tdx_zip_to_csx.py` batch mode + `recover_tdx.bat` drag-and-drop in the TDX folder). |
| 0004 | Nacrt finishing — post-import manual steps + PDF export | ◐ proposal | [brief](0004-nacrt-finishing/brief.md) | Research done 2026-09-20: every manual step except sketch correction is plain XML; the installed exe drives headless from PowerShell (no build) incl. **print-to-PDF with no dialog**. Five delegable tasks T1–T5 in the brief await the user's pick. |
| 0005 | Entrance dimensions — width (plan) × height (profile) at the entrance station | ✅ closed | [brief](0005-entrance-dimensions/brief.md) | Feasibility shown 2026-10-02: ray-cast across the drawn Borders at the decided entrance station gives SB 1220 0.64 × 1.49 m (splays 0.57 × 1.4–1.75), SB 1103 pit 1.47 × 1.68 m; the "ceiling" over SB 1220's entrance is cSurvey's fill join between two wall sequences, not a drawn wall. Awaits the user's rules (source precedence, pit pair, format) and a vouched corpus. |
| 0006 | Wall orientation + merge — which side is the cave; KORAK 2 merges, turns and orders the walls | ◐ validation | [brief](0006-wall-orientation/brief.md) | 2026-10-03: KORAK 2 (`wall_orient.py`) merges a fresh import's wall strokes into one cave border per design (unseen strokes such as a surface line stay out) and turns/orders hand-merged borders; the cave's side voted by the survey. Reproduces the user's hand merges, cSurvey-verified. Published in csx kit v1.6 (2026-10-03). |
| 0007 | Symbol themes — custom SVG signs/pens/brushes, colour vs B/W, chosen per cave | ◐ proposal | [brief](0007-symbol-themes/brief.md) | Viability 2026-10-04: feasible post-import in KORAK 2 with no cSurvey build (glyphs + library pens/brushes spliced into the csx); cSurvey ignores SVG colours, so a theme sets one colour per symbol. User chose signs first (2026-10-04); key = cSurvey sign name; the Illustrator set is split by named groups. Next: T0 oracle ∥ T1 splitter. |
| 0008 | Magnetic declination — rotate a survey to geographic north (Ng), arrow labelled Nm <year> / Ng; 3N › Deklinacija + Gost | ◐ validation | [brief](0008-magnetic-declination/brief.md) | 2026-12-01: T1 spike accepted (found the headless recalc never warped – fixed); T2–T9 built: `declination.py`, KORAK 2 hook, 3a label + guard, dashboard 3N › Deklinacija + Gost, NOAA within 0.005° on 9 live caves. Open: one real cave ticked on the dashboard, end to end on the Drive, then `/publish`. |
| 0009 | Multi-sketch surveys — several TopoDroid sketches of one cave fitted together, kept as branches, drawn apart on the nacrt | ◐ research | [brief](0009-multi-sketch/brief.md) | 2026-12-01: planning. The manual cSurvey merge put the second sketch on the wrong station because "Import existing shots" off leaves the shot map empty (no warp) and Automatic skips the translation. Proposed: merge the raw exports in KORAK 1 by a rigid shift, separate in KORAK 3a. Five questions wait for the user; T1 spike is the gate. |

### Next up (not yet briefed)

- **Headless import (steps 3–4 of the TDX protocol)** — the reflection hypothesis is now confirmed by
  project 0004 (`findings/csurvey_headless_probe.ps1`: `Load` → `Calculate` → `SaveTo` from PowerShell, no
  build). Collapsing import + Save As into the same script is a small follow-on; the MCP surface
  ([reference/mcp-blueprint.md](../reference/mcp-blueprint.md)) becomes a thin wrapper over it.
