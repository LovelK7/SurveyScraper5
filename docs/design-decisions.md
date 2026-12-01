# Design decisions — the record of what was settled, and why

This file is the **decision record** for the cave-dossier feature: material
that was worked out once (mostly in the 2026-08-25/26 sessions with the user)
and is now built into the code. Read it to understand *why* the tool behaves
as it does — not to operate it. Operating instructions live in the
[README](commands.md); the module map for agents/developers is
[_INDEX.md](module-map.md).

Nothing here is a live worklist. When a decision changes, update the section
and note the date; the session journal ([sessions/SESSIONS.md](../journal/SESSIONS.md))
keeps the chronology.

## Contents

- [The idea in one paragraph](#the-idea-in-one-paragraph)
- [The workflow this encodes (two gates)](#the-workflow-this-encodes-two-gates)
  - [How the lifecycle states are decided](#how-the-lifecycle-states-are-decided)
- [Data flow](#data-flow)
- [What `cavedossier report` actually does](#what-cavedossier-report-actually-does)
- [Three-tier verdict](#three-tier-verdict)
- [The rule table](#the-rule-table)
  - [What §5.1 is](#what-51-is)
  - [Where the whole workbook stood (2026-08-26)](#where-the-whole-workbook-stood-2026-08-26)
- [Q&A record (2026-08-26)](#qa-record-2026-08-26)
- [Identity: which number names a cave](#identity-which-number-names-a-cave)
- [Workbook-wide audits — design](#workbook-wide-audits--design)
  - [Cross-check against SB's Fotografija ulaza](#cross-check-against-sbs-fotografija-ulaza)
  - [The staleness guard](#the-staleness-guard)
- [Per-cave photo processing — `photos process`](#per-cave-photo-processing--photos-process)
  - [The queue is invisible from the leaf](#the-queue-is-invisible-from-the-leaf--so-every-run-says-so)
- [Izjava za katastar — filename scheme](#izjava-za-katastar--filename-scheme)
- [People registry and the statement gates (2026-08-30)](#people-registry-and-the-statement-gates-2026-08-30)
- [Field-data intake — matching design](#field-data-intake--matching-design)
  - [A "confirmed absent" line is an observation, and observations go stale](#a-confirmed-absent-line-is-an-observation-and-observations-go-stale)
  - [Leaves that are not caves](#leaves-that-are-not-caves)
  - [One folder, several caves](#one-folder-several-caves)
  - [The third source: the Liburnija LIDAR sheet](#the-third-source-the-liburnija-lidar-sheet)
- [2.1b prefill rules (2026-08-30)](#21b-prefill-rules-2026-08-30)
- [OSZ backfill → SB rules (2026-08-30)](#osz-backfill--sb-rules-2026-08-30)
- [Prod launchers on the Drive (2026-09-02)](#prod-launchers-on-the-drive-2026-09-02)
- [2.1e sastavnica — the Illustrator branch (2026-09-19)](#21e-sastavnica--the-illustrator-branch-2026-09-19)
- [The dashboard — `cavedossier gui` (2026-09-24)](#the-dashboard--cavedossier-gui-2026-09-24)
- [3N entrance: surface legs (2026-09-24)](#3n-entrance-surface-legs-2026-09-24)
- [3N scale bar: beside or under the plan (2026-09-24)](#3n-scale-bar-beside-or-under-the-plan-2026-09-24)
- [3N entrance dimensions: splays first, walls as fallback (2026-10-02)](#3n-entrance-dimensions-splays-first-walls-as-fallback-2026-10-02)
- [3N predefined cSurvey settings: file vs app (2026-10-03)](#3n-predefined-csurvey-settings-file-vs-app-2026-10-03)
- [3N mapping per cave, edited in the dashboard (2026-10-03)](#3n-mapping-per-cave-edited-in-the-dashboard-2026-10-03)
- [3N wall orientation: merged walls, fixed in KORAK 2 (2026-10-03)](#3n-wall-orientation-merged-walls-fixed-in-korak-2-2026-10-03)
- [3N wall merge: KORAK 2 merges the walls itself (2026-10-03)](#3n-wall-merge-korak-2-merges-the-walls-itself-2026-10-03)
- [Sastavnica Ekipa: the rest of the team, clear of the label (2026-10-03)](#sastavnica-ekipa-the-rest-of-the-team-clear-of-the-label-2026-10-03)
- [Sastavnica template v2 (2026-10-03)](#sastavnica-template-v2-2026-10-03)
- [3N file suffixes renamed (2026-10-04)](#3n-file-suffixes-renamed-2026-10-04)
- [3N KORAK 3a: the layout menu drawn as sheets (2026-10-04)](#3n-korak-3a-the-layout-menu-drawn-as-sheets-2026-10-04)
- [4O OSZ provjera: the obligatory fields, before 3N (2026-10-04)](#4o-osz-provjera-the-obligatory-fields-before-3n-2026-10-04)
- [3N KORAK 4 overwrites the OSZ in place (2026-10-04)](#3n-korak-4-overwrites-the-osz-in-place-2026-10-04)
- [4F: the processed photo replaces the original (2026-10-04)](#4f-the-processed-photo-replaces-the-original-2026-10-04)
- [4F: a processed photo is never bigger than its original (2026-10-04)](#4f-a-processed-photo-is-never-bigger-than-its-original-2026-10-04)
- [3N symbol themes: applied after import, keyed by TopoDroid name (2026-10-07)](#3n-symbol-themes-applied-after-import-keyed-by-topodroid-name-2026-10-07)
- [Dashboard help: a "?" on every part of the page (2026-10-08)](#dashboard-help-a--on-every-part-of-the-page-2026-10-08)
- [Registar udruga: CroSpeleo is the ground truth (2026-10-04)](#registar-udruga-crospeleo-is-the-ground-truth-2026-10-04)
- [3N entrance dimensions: a drawn pit rim beats the splays (2026-10-22)](#3n-entrance-dimensions-a-drawn-pit-rim-beats-the-splays-2026-10-22)
- [6P predaja: the archivist's last gate, one click (2026-10-22)](#6p-predaja-the-archivists-last-gate-one-click-2026-10-22)
- [The SUE gate moves to 6P; 5D judges CroSpeleo only; izjave are CroSpeleo's (2026-10-22)](#the-sue-gate-moves-to-6p-5d-judges-crospeleo-only-izjave-are-crospeleos-2026-10-22)
- [The dashboard on the Drive: one launcher, every .bat retired (2026-10-22)](#the-dashboard-on-the-drive-one-launcher-every-bat-retired-2026-10-22)
- [6P fills Z, Zagađenost and Ledenica from the OSZ (2026-10-23)](#6p-fills-z-zagađenost-and-ledenica-from-the-osz-2026-10-23)
- [Gost: 3N for a survey that is not in SB (2026-11-25)](#gost-3n-for-a-survey-that-is-not-in-sb-2026-11-25)
- [3N cross-sections: beside the cut, with cSurvey's own marker (2026-11-29)](#3n-cross-sections-beside-the-cut-with-csurveys-own-marker-2026-11-29)
- [3N cSurvey start-up: NGen, from the dashboard (2026-12-01)](#3n-csurvey-start-up-ngen-from-the-dashboard-2026-12-01)
- [4G locality map: a web map, Lokalitet by scale tier (2026-12-01)](#4g-locality-map-a-web-map-lokalitet-by-scale-tier-2026-12-01)
- [3N magnetic declination: Ng by cSurvey's own correction, opt-in per cave (2026-12-01)](#3n-magnetic-declination-ng-by-csurveys-own-correction-opt-in-per-cave-2026-12-01)

---

## The idea in one paragraph

A **dossier** is one cave's folder — except it lives in memory instead of on
Drive. Building it means walking up to each source in turn (the SB row, the
files on Drive, the processed survey, the filled zapisnik, the isječak karte,
the processed photos), copying what that source knows into one object, and then
asking a fixed list of rules: *is anything mandatory still missing?* The answer
is what `cavedossier report` prints. Later milestones use the same object to
**write** the OSZ and to update SB — nothing else in the tool has to know where
a value originally came from.

Because the tool is being built source by source, the dossier records **which
sources have actually been gathered**. That is the difference between "this cave
has no entrance photo" and "nobody has looked in the photo folder yet", and the
whole gating design hangs on it.

## The workflow this encodes (two gates)

> **Amended 2026-10-22** — see [The SUE gate moves to 6P](#the-sue-gate-moves-to-6p-5d-judges-crospeleo-only-izjave-are-crospeleos-2026-10-22).
> The two gates stand, but **izjave are not part of gate 1**, and gate 1 is no
> longer a 5D rule level: it is 6P's last gate (`predaja/gate.py`). 5D judges
> only gate 2, CroSpeleo. The text below is the 2026-08-26 record as written.

A cave moves through SB in a handful of states, and there are **two gates**, not one.

```text
   Za istražit ──explored──► Nesređeni ──Nacrt + OSZ + foto + pločica + izjave──► Istraženi
   not explored yet          "fali nacrt         ▲                                 has a SUE
   no SUE number              i zapisnik"        │                                 number
                                            ┌────┴──────────────────┐
                                            │ GATE 1 — katastarski  │  ← this tool's gate
                                            │ broj (SUE)            │
                                            └───────────┬───────────┘
                                                        │ "almost a certain go"
                                                        ▼
                                            ┌───────────────────────┐
                                            │ GATE 2 — CroSpeleo    │  ← crospeleo-automation
                                            │ (Protokol v6)         │     submits; we pre-check
                                            └───────────────────────┘
```

**Gate 1 — katastarski broj (SUE).** The society's own acceptance step: a
readable Nacrt PDF, an OSZ with its mandatory fields filled, entrance photo(s),
a pločica, and an *Izjava za katastar* for every author (sketch **and** photo).
Passing it earns the cave its SUE number. That is why the SUE number is **not a
requirement of gate 1** — it is the *output*. Old caves are the standing
exception: a 1960 exploration has no pločica and never will, and it can still be
given a katastarski broj.

**Gate 2 — CroSpeleo.** The stricter national bar, a strict superset of gate 1:
adds isječak karte, georef zapis, izvor koordinata, vertikalna razlika,
istražile udruge, and the SUE number itself. The submission stays
crospeleo-automation's job downstream; this tool only pre-checks, so nothing
reaches that tool with a known-missing field.

**The queue is everything that is not Istraženi** — za istražit, nesređeni,
sudjelovanje, and the rows carrying neither a SUE number nor a flag.

### How the lifecycle states are decided

Not by guesswork: the definitions are lifted from SB's **own Power Query**
(`Formulas/Section1.m` inside the workbook), so the tool and the Excel views
cannot drift apart.

| State | SB view | Filter | In the view | Assigned by the tool |
|---|---|---|---|---|
| **Istraženi** | `IO_v2_1` | `Katastarski broj SUE` is not empty — that is the entire filter | 885 | 885 |
| **Za istražit** | `ZI_v2_1` | Napomena contains `za istražit` | 199 | 199 |
| **Nesređeni** | `NO_v2_1` | Napomena contains `neistraženo`, `fali nacrt`, `fali zapisnik`, `<5 m`, `puhalica`, `ponor`, `ponoviti`, `nastaviti` or `umjetan objekt` | 221 | 179 |
| **Sudjelovanje** | `S_v2_1` | Napomena contains `sudjelovanje` — another society's cave that SUE took part in | 77 | 28 |
| **Nesvrstano** | *(none)* | no SUE number and no flag of any kind | — | 19 |

Live workbook, 2026-08-28; 1310 named rows. The two count columns differ
because **SB's views overlap and the tool's states do not**: a row shows up in
every view whose filter it matches, while the dossier assigns exactly one state
by precedence — SUE number → queue flag → outstanding work → provenance. So the
42 Nesređeni rows the tool "loses" are 29 that already hold a SUE number and 13
that are really still *za istražit*; the 49 sudjelovanje rows are ones where
outstanding work or a SUE number outranks the provenance note.

Nesređeni deliberately outranks sudjelovanje — a cave we only took part in that
still says "fali nacrt" belongs on the worklist. The dossier keeps the Nesređeni
keywords that hit even when another state wins.

The **Sudjelovanje** view was added to the workbook by the user on 2026-08-28
(`S_v2_1`, `Text.Contains([Napomena], "sudjelovanje")`) — the same keyword this
tool matches on, verified against the live file, so the two agree row for row.
Recognising the state is what shrank the unclassified list from 47 rows to 19.

The filters themselves, an M snippet to re-extract them from the workbook, and
the applied *exclude za-istražit from Nesređeni* edit are in
[sb-powerquery.md](../stages/2B-baza/docs/sb-powerquery.md).

## Data flow

```text
                       config.yaml  +  .env          core/config.py → Settings
                                  │                  (which workbook? SANDBOX or LIVE?)
                                  ▼
  !Speleo_baza_SUE_v3.0.xlsm ─► SBReader ─► CaveRow ─► build_from_sb ─► CaveDossier
      (Excel, read-only)       sb/loader.py  one row   dossier/         the in-memory
                                                       sb_mapper.py     "cave folder"
                                                                             ▲
   Drive archive dirs   ·······························  intake      (M2, next)
   survey from 2.1a     ·······························  handoff     (M5)
   filled zapisnik      ·······························  OSZ fetcher (M4)
   isječak karte        ·······························  georef      (M3 ✅)
   processed photos     ·······························  2.1d  ✅  (mover: M6)
                                                                             │
                                                                             ▼
                                                          evaluate()   dossier/gating.py
                                                                             │
                                                  ReadinessReport ◄──────────┘
                                                  (one verdict per gate)
                                                                             │
                                              render() → console  dossier/report.py
```

Dotted lines are the sources that are **not implemented yet**. Their rules do
not fail — they report as *not checked yet*.

## What `cavedossier report` actually does

Using `report --cave 570` as the example:

1. [core/config.py](../stages/0P-platform/src/cave_dossier/core/config.py) reads `config.yaml` +
   `.env` into a `Settings` object and resolves the workbook — LIVE by default,
   FALLBACK onto the local copy on conflict, SANDBOX when forced. The banner you
   see first is printed from this.
2. [sb/loader.py](../stages/2B-baza/src/cave_dossier/sb/loader.py) opens the workbook read-only
   (openpyxl), finds the header row by scoring rows against the configured
   column names, and returns the matching row as a `CaveRow` — the raw cells
   plus its **Excel row number** (the handle M6 will write back through).
3. [dossier/sb_mapper.py](../stages/5D-dosje/src/cave_dossier/dossier/sb_mapper.py) turns those raw
   cells into typed dossier fields: numbers parsed, `Sinonimi` split, `Autori
   nacrta` split into people (society bracket peeled off as a flag), the
   `za istražit` marker parsed out of Napomena, and the **lifecycle state**
   derived. It then marks `Source.SB` as gathered.
4. [dossier/gating.py](../stages/5D-dosje/src/cave_dossier/dossier/gating.py) runs the rule table.
   Each rule declares which source feeds it **and which gate it belongs to**;
   rules whose source is missing are set aside as *unchecked* instead of run.
5. [dossier/report.py](../stages/5D-dosje/src/cave_dossier/dossier/report.py) prints identity →
   SB status → data → **both gate verdicts**. `--json` prints the dossier object
   instead (raw SB row omitted), which is what later stages will consume.

Nothing in this path can modify the workbook: reads go through openpyxl, and the
only write path in the package ([sb/safe_io.py](../stages/2B-baza/src/cave_dossier/sb/safe_io.py),
xlwings/Excel-COM with backups) is dormant until M6. See
[sb-write-back-design.md](../stages/6P-predaja/docs/sb-write-back-design.md).

## Three-tier verdict

| Tier | Meaning | Effect on a gate |
|---|---|---|
| **BLOCKER** | A mandatory thing is genuinely missing or invalid | blocks |
| **warning** | Worth your attention, you decide | does not block |
| **not checked yet** | The rule's source has not been gathered — the tool has not looked | blocks *if* that rule could block |

A gate passes only when it has no blockers **and** nothing blocking is left
unchecked.

## The rule table

Every rule lives in [dossier/gating.py](../stages/5D-dosje/src/cave_dossier/dossier/gating.py).
**Gate 2 includes every gate-1 rule**; the last column lists only what it adds.

| Source | Gate 1 — katastarski broj | Gate 2 adds |
|---|---|---|
| **SB** (working) | Ime objekta · Lokalitet · Najbliže mjesto · Razdoblje istraživanja · Autori nacrta · Dubina | Interni katastarski broj (SUE) |
| **SB** (working) | Koordinate ulaza · Broj pločice — blockers if the exploration year is ≥ 2015, warnings otherwise (§5.1); kaverne exempt from the pločica rule (§5) | |
| **ARCHIVE** (next) | Nacrt PDF · Zapisnik (OSZ DOCX) · Fotografija ulaza (§5.1) | |
| **STATEMENTS** (✅ 2026-08-30) | Izjava za katastar **per author** (drawing + photo, registry- and scope-aware) | *warnings*: a named person (recorder, team member) with no izjava on file · a person missing from the registry |
| **SURVEY** (M5) | Horizontalna duljina | Vertikalna razlika (falls back to Dubina) |
| **OSZ** (M4) | Podrijetlo imena · Položaj i pristup · Vrsta objekta · Hidrogeološka funkcija · Hidrološka karakteristika · Osnovni opis s tehničkim podacima · Perspektiva daljnjeg istraživanja · Zapisničar · Članovi ekipe · Širina ulaza · Visina/duljina ulaza | Izvor koordinata · Istražile udruge |
| **MAP** (M3 ✅) | — | Isječak karte · Georef zapis |
| **PHOTOS** (2.1d) | *warnings only*: photos over the size budget, or not renamed to `<SUE>_…` | |

Warnings that never block either gate: the SB `Fotografija ulaza` flag
disagreeing with the archive, an author flagged as drawing for another society,
a malformed `Razdoblje istraživanja`, and the queue-state note.

### What §5.1 is

**Protokol v6** is the Ministry's rulebook for the national cave cadastre
(`docs/protocol_katastar_speleoloskih_objekata_RH_v6.md` in
crospeleo-automation). Two of its sections drive rules here:

- **§6.1, Tablica 2** — the mandatory-field matrix. Fields marked `*` are
  mandatory, `**` advisory. Most gate-2 rules come from that table.
- **§5.1** — the *year-conditional* rule: GPS coordinates, an entrance
  photograph and the entrance pločica are mandatory **only if the exploration
  started in 2015 or later**. Older caves are exempt. That is exactly the
  exception the user described — a pre-2015 cave without a pločica can still get
  a katastarski broj — so the tool drops those three checks to warnings when the
  exploration year is earlier or unreadable. §5 adds one more exemption:
  caverns (`kaverna`) never need a pločica.

The year is read from `Godina ili period istraživanja`, falling back to `Godina
zadnjeg istraživanja`, and the **earliest** 4-digit year in the cell decides (so
`2018-2019` → 2018).

### Where the whole workbook stood (2026-08-26)

The gate-1 rules run over all 1294 named rows. SB was the only gathered source,
so this measured SB data quality alone:

| Gate-1 blocker | Rows |
|---|---|
| Dubina missing | 292 |
| Broj pločice missing (post-2015 caves) | 238 |
| Autori nacrta missing | 145 |
| Razdoblje istraživanja missing | 10 |
| Najbliže mjesto missing | 7 |
| Lokalitet missing | 1 |

Gate 2 adds 409 rows with no SUE number — which is simply "everything not yet
Istraženi". 108 rows carry an author with an outside-society bracket.

## Q&A record (2026-08-26)

The user's answers from the M2 kickoff, recorded so no session — human or agent
— has to re-ask. Each is built into the code as described.

| # | Answer | What the code does with it |
|---|---|---|
| A2 | `Duljina` = **stvarna duljina** (total length), not horizontal | SB `Duljina` stays total length; *Horizontalna duljina* is expected from the survey (2.1a) and stays unchecked until M5 |
| A3 | `Z` / kota ulaza lives only in SB + OSZ, never reaches CroSpeleo | Stored as `georeference.z_m`, displayed, never gated |
| A5 | Authors are comma-separated in practice; `(SOV)` is a **flag** meaning the sketch came from outside SUE; the column needs cleaning | The bracket is peeled off the name into `drawing_author_societies` and surfaced as a warning; a bare year in brackets (`Malez, M. (1960)`) is *not* treated as a society |
| A6 | Photo author is most reliably in the OSZ; filenames usually carry it too, and the two should agree | Photo authors will be read from the OSZ (M4) and cross-checked against filenames at intake; the per-author izjava check already has its slot |
| B1 / B2 | Two gates; the SUE number is the *reward* for passing gate 1 | `GateLevel.SUE` vs `GateLevel.CROSPELEO`; the SUE-number rule moved to gate 2 only |
| B3 | The queue is everything not in Istraženi | `LifecycleState` + `dossier.is_queued`; queue state is reported as context, never as a failure |
| B4 | Missing `Autori nacrta` blocks gate 1 | Blocker at gate 1 |
| B5 | Protokol v6 stands | §5.1 / §5 kept as ported |
| B6 | Exit codes `1` ready, `0` not ready, `99` error | Implemented; `--gate {sue,crospeleo}` picks which gate the code reports on (both always printed) |
| C1 | The SUE number is the filename key across nacrt / OSZ / photos; `_A` was *dopunski zapisnik*, now superseded by updating the OSZ in place | Intake will resolve by `Link Nacrt` / `Link Zapisnik` first, then padded SUE; `_A` files count as the same cave and get flagged as legacy |
| C2 | `Izjava_<Initial><Prezime>[_<Lokalitet>].pdf`; a locality-scoped izjava does **not** cover caves outside that locality; the `!!!` text files are the missing-izjava lists | Locality scope becomes a gate-1 rule at intake; the person registry comes from the crospeleo port |
| C3 | One photo suffices; the *za istražit* photo folder is a **staging queue**, not a repo — photos move into `!!Fotografije ulaza` and take the SUE prefix when the cave earns its number | Modelled as part 2.1d; the mover becomes a delivery action at M6 |
| C4 / 1 | Before a SUE number exists the cave's ID is its **Redni broj** | `dossier.serial_number` + `working_id`; the staged-photo matcher proposes `SB_<Redni broj>_…` |
| 2 | Photo budget: cut 7 MB down to 1–2 MB, "resize to screen size" (FastStone) | Gate warns above **2 MB**; the processing targets (1920 px long edge, 1.5 MB) are in `config.yaml` under `photos:` |
| 4 | The column is now **`Autori nacrta ili izvor`** — for queued caves it holds the finder/source, not a survey author | Config renamed, with `sb.column_aliases` so the old spelling still reads; the gating label follows; `sb audit-authors` flags citation-shaped values |
| 5 | List the unclassified rows | `cavedossier sb unclassified` |
| 6 | Staged photos keep free names but gain an SB_<Redni broj> prefix; needs a name-matching exercise | `cavedossier photos match-queued` |
| — | **2.1d entrance-photo processing** is a missing pipeline part | Added to [ARCHITECTURE.md](../ARCHITECTURE.md) as part 2.1d, plus `Source.PHOTOS`, a gate-1 warning for oversized / unrenamed photos, and the `photos/` module |

## Identity: which number names a cave

Settled 2026-08-26. A cave has **two** identifiers over its life, and the
handover between them is the last step of gate 1:

| | Before gate 1 | After gate 1 |
|---|---|---|
| Identifier | **Redni broj** (SB column) | **Katastarski broj SUE** |
| In the dossier | `serial_number` | `sue_number` |
| Used for | intake folders, staged photo prefixes, any processing | archive filenames (`954.pdf`, `954.docx`, `954_…jpg`) |

`dossier.working_id` resolves the pair: the SUE number when it exists, the Redni
broj otherwise. Note the third number that is **not** an identifier: the Excel
row (`sb_row_number`) is only the write-back handle for M6 — it shifts whenever
a row is inserted above.

> The Redni broj is stable only going forward: the v3.0 restructure renumbered
> the column wholesale, which is why files still named after the *old*
> Za-istražit broj (`478_…`) need re-prefixing. `cavedossier photos match-queued`
> does that mapping. Redni-broj prefixes carry an `SB_` marker (`SB_1234_…`,
> user 2026-08-30) so the number never reads as a katastarski broj; SUE
> prefixes stay bare.

## Workbook-wide audits — design

Some problems are only visible as a column-wide sweep, and are only fixable in
Excel — so `sb audit-authors`, `sb unclassified` and `photos match-queued` are
read-only worklists (commands in the [README](commands.md#commands)).

`sb audit-authors` (first run, 2026-08-26) reported **483 rows** across six
flags: `single_name` 172 (a bare first name like "Renata"), `society` 108,
`placeholder` 96 (a "/" meaning nobody), `conjunction` 93 (split on "i" —
verify the halves are two people), `empty` 49, `citation` 2 (a literature
source such as `Malez, M. (1960)`, not a survey author).

`photos match-queued` matched the free-form files in the staging folder against
SB and proposed `SB_<Redni broj>_<rest>`, replacing a stale old-number prefix
where there was one (**52 of 52 matched**, 2026-08-28). It was a **one-off
sweep** — it existed to name the unidentified entrance photos already sitting in
the queue, that job is finished, and it is not run any more (user, 2026-09-01);
the standing per-cave step is `photos process` below. Evidence, weighed rather
than ranked — two independent signals agreeing is the strongest result:

| Evidence | Example | Note |
|---|---|---|
| plaque number | `051-550_…`, `… 051 418 …` | strongest single signal |
| cave name or **synonym** | `Poljička Kosa_…`, `Goli breg 4` → *Sik Šits* | longest match wins; an exact whole-stem match is accepted at any length, which is what resolves `ak 47.jpg` → *AK-47* |
| old Za-istražit broj | `478_…`, `479 (1)` | the number the file already carries — stale since the v3.0 renumbering, so it is *replaced*, not kept |
| manual mapping | `Jama GB 1` → 812 | `photos.manual_matches` in config.yaml, for abbreviations no rule can reach |

The proposed name is **`SB_<Redni broj>_<Ime objekta>_<sve ostalo>`** — the
number alone is unreadable in a folder listing, and most of these filenames
already carry an author or a description worth keeping after it. The cave name
is only inserted when the filename does not already contain it, illegal
filename characters in a name are replaced, and the longest resulting path is
224 chars (Windows allows 260).

Two signals that disagree are reported as a **conflict** and propose nothing.
`--apply` performs the renames (dry run is the default); it never touches
conflicts, unmatched files or already-correct names, and never overwrites an
existing target.

### Cross-check against SB's Fotografija ulaza

The photo folder is ground truth; the SB cell is a human-maintained claim about
it. `photos check-flag` reports every cave that has a staged photo but is not
flagged `DA` — the list to fix in Excel. It also prints any non-photo file in
the folder (a stray `.mp4`, say) rather than skipping it silently: quietly
ignoring unknown extensions is exactly how four `.jfif` entrance photos went
uncounted until 2026-08-28.

### The staleness guard

Promoting a queued cave's photos into `!!Fotografije ulaza` under its new SUE
number is a manual step, and it gets forgotten — especially when newer photos
arrive and nobody goes back for the old ones. The result is photos of long-since
explored caves sitting in the staging queue forever.

So every run checks it: a staged photo whose cave **already has a SUE number**
is flagged *PROMOTE or DELETE*, shown with the name it would carry in the main
archive (`<padded SUE>_…`), and deliberately excluded from the Redni-broj
rename — stamping the pre-SUE id on it would only bury the problem. `--apply`
never touches those files; promoting or deleting is the operator's call.

As of 2026-08-28 the folder is clean: **0 of 52** staged photos belong to an
explored cave. The check is a standing guard, not a cleanup.

## Per-cave photo processing — `photos process`

Settled 2026-09-01. The standing 2.1d step works on **one cave at a time**, from
the cave's `SB_<Redni broj>_…` **intake leaf** under `!Za digitalizirat` — the
same folder `osz prefill` / `osz backfill` already use, so a cave's survey files,
its zapisnik and its photos are resolved from one place. It produces

    SB_<Redni broj>_<Ime objekta>_<Autor>_<n>.jpg

downsized to the `photos:` targets in config.yaml (1920 px long edge, 1.5 MB).

| Decision | Why |
|---|---|
| **Copies, never in-place edits** | The optimal output resolution is not settled yet (user, 2026-09-01), so the originals stay untouched and a re-cut at another `--long-edge` is free. `--overwrite` re-writes existing copies; without it they are skipped. |
| **No `--apply` — it writes** | The dry-run-by-default habit the rest of the tool follows exists to protect files a command would *change*. This one only ever ADDS: originals stay byte-for-byte, an existing copy is skipped rather than overwritten, nothing leaves the folder. So there was nothing to protect and the flag was pure friction (user, 2026-09-01). `--dry-run` still prints the plan; a stale `--apply` is accepted as a silent no-op. `photos match-queued`, which renames in place, keeps its `--apply`. |
| **Copies land beside the originals** | Chosen over a `obrađene/` subfolder: one flat leaf is what the operator already browses, and the `SB_<broj>` prefix is enough to tell input from output. |
| **A run never eats its own output** | `source_photos` excludes anything already prefixed `SB_<this cave's broj>`, so a second run is a no-op rather than squaring the file count. Another cave's `SB_<broj>` prefix is still treated as raw material — it means a photo landed in the wrong folder, not that it is processed. |
| **Author from the OSZ cell `Autor fotografije ulaza`** | The zapisnik is where the society records it; nothing else on Drive knows it. `--author` overrides for caves with no OSZ yet. A full name becomes the archive's own spelling — `Lovel Kukuljan` → `LKukuljan`, matching `MDevcic` / `TMarkanjević` / `SClashin` in `!!Fotografije ulaza` (note: **no dot**, unlike SB's `L.Kukuljan` shorthand). Several people join with `-`. |
| **A missing author drops the component** | `SB_1220_Hrđava špilja_1.jpg` — never a placeholder, never a guess from `Fotografirali` or the SB author column. |
| **Always a numeric suffix** | Caves routinely have several entrance photos; a bare `<broj>_<ime>_<autor>` would collide on the second one. |
| **Output is always JPEG** | The archive is uniformly `.jpg`, and these are photographs. `.heic` is *reported*, not silently dropped — Pillow needs `pillow-heif`, which is not a dependency. **Superseded 2026-10-15:** iPhone `.heic` photos started arriving, so `pillow-heif` joined the `[photos]` extra and they are converted to JPEG; the report remains the fallback where it is not installed. |
| **Quality descends, size never wins over sharpness** | Qualities 92→70 are tried until the file fits the budget; the floor is kept even when it still misses. An honestly oversized copy is a visible fact the gate already warns about (`gating.MAX_ENTRANCE_PHOTO_BYTES`, 2 MB), a mushy one is a silent loss. |
| **Never upscales** | A photo already under the long-edge target is copied at its own resolution. |
| **A JPEG that needs nothing is copied byte-for-byte** | Within the long-edge target *and* within the budget → `shutil.copy2`, no re-encode. Every re-encode is generational loss, and on an already-compressed phone photo it actually *grows* the file (0.25 MB → 0.35 MB, observed on SB 1250). |
| **`STATS.png` and friends are skipped** | An intake leaf holds images that are not entrance photos — chiefly the cSurvey stats screenshot, which recurs leaf after leaf (user, 2026-09-01). The list is config (`photos.ignore_filenames`), entries are fnmatch patterns, and matches are **listed as skipped on every run**: quietly dropping files by name is how four `.jfif` photos went uncounted for two years. They are removed before the numbering, so a `STATS.png` never shifts a photo's index. |
| **Not the filing step** | Moving the copies into `!!Fotografije ulaza` and renaming `SB_<Redni broj>` → katastarski broj happens when the cave earns its SUE number — still manual, still a separate step (the 2.1d mover, backlog). |

Fail-soft as everywhere: a missing OSZ, a missing `lxml`, an unreadable zapisnik
or a missing intake leaf each become a printed note, never an exception — losing
the author costs one filename component, not the run.

### The queue is invisible from the leaf — so every run says so

Settled 2026-09-01, from the real SB 811. A cave's photos can be in two places:
its intake leaf, and the `…za istražit` staging queue. `photos process` only
reads the leaf, so a cave whose photos are all still queued processes cleanly
and reports *nothing to do* — the worst possible answer, because it looks like
success. SB 811 was exactly that: an intake leaf with survey files and no
photos, four entrance photos sitting in the queue.

So **every exit of `photos process` ends with a queue check** — including the
"nothing to do" and "no intake folder" exits, which are the ones that need it
most — and prints the command that fixes it:

```
⚠ 4 fotografije ove jame još stoji u redu čekanja (!!Fotografije ulaza za istražit):
      SB_811_Possibile Grotta_13 ulaz 051 418 (1 of 1) sz.jpg
      …
  Prebaci ih u intake mapu pa ponovno pokreni obradu:
      cavedossier photos pull-staged 811 --apply
```

| Decision | Why |
|---|---|
| **Matched on the `SB_<broj>_` prefix alone** | The 2026-08-28 sweep named all 52 staged files, so the prefix *is* the queue's index — re-running the name/plaque matcher to learn what a filename already states would be a needless SB read. A staged photo that lost its prefix is not found here; `photos check-flag` still surfaces those. |
| **`pull-staged` MOVES, it does not copy** | The queue is a staging area, not a repository (decision C3) — a photo that stayed in both places is the leak the staleness guard exists to catch. |
| **The `SB_<broj>_` prefix is dropped on the way in** | Inside the cave's own `SB_<broj>_…` leaf it is redundant — and it *must* go: `source_photos` reads that prefix as "already processed output", so a pulled photo would otherwise be invisible to the very command meant to process it next. |
| **It creates the leaf when the cave has none** | A queued cave routinely has no intake folder yet — that is precisely why its photos are still queued. Named by `prefill.intake_folder_name`, the one function every step that may create a leaf now shares. |
| **`pull-staged` keeps `--apply`** | Unlike `process`, it moves files out of one folder and creates another — the guard `photos match-queued` and `intake map` use is the right one here. The hint prints the `--apply` form, so it is still one paste. |

Ran on SB 811 end to end (2026-09-01): 4 photos pulled, queue left empty for
that cave, then processed to `SB_811_Possibile Grotta_1..4.jpg`.

First live run (2026-09-01, on copies of real field photos): 6.92 MB /
3468×4624 → 1.23 MB / 1440×1920, which is the same result the manual FastStone
"resize to screen size" workflow produced.

## Izjava za katastar — filename scheme

Settled 2026-08-26. Filenames in `!!Izjave za katastar RH` read as
`Izjava_<Osoba>[_<Opseg>].<ext>`:

| Example | Meaning | Covers |
|---|---|---|
| `Izjava_ABahović.pdf` | no suffix → **universal** | every cave |
| `Izjava_ACiceran_Šverda.pdf` | **locality** scope | caves whose `Lokalitet` is Šverda — the same author elsewhere needs a new izjava |
| `Izjava_MMarić_Kaverna-Učka.pdf` | **single-cave** scope (also `Kotluša`) | that one cave; both are exceptions, not the rule |
| `Izjava_SKapidžić-Antolič.pdf` | a **double surname**, hyphen-joined | not a scope at all |

The hyphen is what makes this parseable: it keeps a married double surname
together, so an underscore always means scope. The one legacy underscore form is
listed explicitly in `archive/izjave.py` until the file is renamed. Files
starting with `!` are templates and the society's own missing-izjave lists
(`!!!Fale_Brane.txt`), never izjave.

Scope resolution compares the suffix against the cave's `Lokalitet`, then its
name and synonyms — diacritic-insensitively. Since 2026-08-30 this IS a gate-1
rule: the statements dir is shared (not per-cave), so it gets its own gathering
step (`Source.STATEMENTS`) and does not wait for archive intake — see the next
section.

## People registry and the statement gates (2026-08-30)

**The registry.** `data/people/registry.json` — one committed, hand-curated
JSON, loaded by [people/registry.py](../stages/5O-osobe/src/cave_dossier/people/registry.py).
One entry per person; `name` in full `First Last` form derives its
abbreviation aliases automatically at load time (`L.Kukuljan`, `LKukuljan`,
`Lovel K.` …), so the file mostly holds bare names. The design is the
crospeleo-automation port (docs/PORTING.md): derived aliases with **collision
detection** (a key two people claim resolves nobody — never guess), curated
`aliases` entries that win over derived keys (crospeleo's `S.M.` case; ours:
`S.Antolič` likely belongs on `SKapidžić-Antolič`), no global surname-only
keys, exact-key resolution only (no fuzzy). Entries seeded from the izjava
files are still in token form (`ABahović`); they match the izjava and SB's
`A.Bahović` shorthand but not an OSZ's full spelling — **upgrade them to full
names as they are learned**. Committing real names follows existing repo
practice (config.yaml manual matches, test fixtures) — crospeleo's *scraped*
mirror is gitignored PII, but its *curated* registry files are committed, and
this file is all curation.

**Linking people to statements.** The izjava's person token, SB's shorthand
and the OSZ's full name all normalize into the registry's key space, so
`Izjava_LKukuljan.pdf` ↔ `L.Kukuljan` ↔ `Lovel Kukuljan` are one person. The
per-run linkage snapshot (person → izjave, orphans) lands as JSON in
`runs/people/statements-index.json` (`cavedossier people check`); the registry
stays the only curated record.

**Author vs finder — the single criterion (user, 2026-08-30).** SB's `Autori
nacrta ili izvor` cell mixes two groups: **survey authors**, who need an
izjava, and **cave finders/sources**, who do not. The distinguishing rule is
the spelling alone: authors are consistently written **`N.Surname`**
(initial·dot·surname — `L.Kukuljan`, `S.Kapidžić-Antolič`), finders every
other way (bare first names, full names, phrases). Encoded as
`core/people.is_author_shorthand`; only names it accepts enter the statement
gates and the `people check` SB sweep — finders get no entry, no blocker, no
warning, and are deliberately not scraped into the registry. Measured effect
on the first live run: the unresolved-SB-authors list dropped from 125 noisy
names to **28 real authors**. (The rule applies to that SB cell only —
recorder/team names come from the OSZ, where everyone listed took part.)

**Deceased people are exempt** (user, 2026-08-30): `"deceased": true` on a
registry entry means a statement cannot be obtained, so the person gets no
gate blocker, no warning, and is never listed as missing an izjava — their
absence is a fact, not a finding. First entry: V.Malnar. `people check`
sorts its people-lists by the caves' exploration years, newest first,
because a recent author is chase-able and an old one is the hard case.

**The two statement gates.**

| Gate | Severity | Rule |
|---|---|---|
| 1 (SUE) | BLOCKER | Every **author** (drawing + photo, separately — the SUE 575 lesson) needs an izjava **whose scope covers this cave**. "Has an izjava, but it is scoped to another locality" is its own blocker message. |
| 2 (CroSpeleo) | warning | Every **person** the dossier names (recorder, team members too) with no izjava on file at all; and every person the registry cannot resolve (aliases unassessable). Advisory by design — only authors are hard-gated — and a person already blocked at gate 1 is not repeated. |

The gate-2 per-person warning is the user's request of 2026-08-30 ("warn if
the person is missing a statement"); it sits at gate 2 because that is where
the full CroSpeleo submission types these people in. `cavedossier people
check` is the same check registry-wide, off any one cave: people without an
izjava, izjave without a person, and every SB author cell swept through the
registry.

## Field-data intake — matching design

`!!!Digitalizacija/!Za digitalizirat` holds the raw material per cave. Its
**leaf** folders (any depth — the tree runs 1–3 levels) each get a **Redni
broj** prefix: `SB_<Redni broj>_<Ime objekta>_<original name>`. Nothing is ever
stripped, because the original name carries the collector and the local id.

**Numbers in these folder names are a suggestion, never evidence.** They are old
*Za istražit* numbers (user, 2026-08-29), and SB keeps those in Napomena as
`za istražit, NNN, …` — so `old_queue_candidates` looks them up there and prints
what it finds. But the numbering collides across campaigns: of 20 folder numbers
checked against the live workbook, 5 resolved and every one pointed at a Šverda
cave while the folder sat in a Veprinac LIDAR group. So a number never drives a
rename on its own; a folder carrying nothing else stays unresolved.

Matching therefore leans on names, in four passes (see `core/matching.py`):
exact stem → SB name inside the folder name → folder name inside the SB name
(unique hits only) → same words in any order (`Grotta possibile` → *Possibile
Grotta*). Two config hooks close the rest: `intake.manual_matches` (fragment →
Redni broj, for spelling variants like *Bilova* → *Billova ponikva*) and
`intake.new_entries`, which marks a folder as a cave SB does not have yet —
needed because a new cave often resembles an existing name (`Božur_Frustuck` is
**not** *Božur* 1087).

### A "confirmed absent" line is an observation, and observations go stale

`intake.new_entries` used to be an unconditional veto: any folder matching a
listed fragment had `match.cave` set to `None` and was reported as "confirmed
absent from SB". But SB only ever grows, and such a line records what was true
on the day it was written. By 2026-09-19 nine of the eighteen lines were
suppressing **exact-name** hits on rows 1440–1456 — *Nikad više* (1456,
051-837), *Ciciklama* (1440), *Mune14* (1441), *Munina* (1443), *Flaviator*
(1444), *Mune24* (1447), *Logor špilja* (1448), *Ona je glonđa* (1453), *Jama
na gradilištu* (1455) — all entered by V. Fabijančić weeks after the list was
made. The run kept saying "confirmed absent from SB (overrides a lookalike
match)" while quietly discarding the row it had just found, and the folders
went unnumbered with no signal that anything was wrong. The message was doubly
misleading: for the other nine lines there was no match to override at all.

The fix is not to let the matcher win. That would mis-number exactly the case
the list exists for — a genuinely new cave named like an existing row. Instead
the override keeps winning but **stops destroying its evidence**: the discarded
cave is kept on `IntakeMatch.overridden`, and `stale_override` flags the
contradiction. `intake map` prints it as `!  STALE OVERRIDE` with the row it
found, proposes nothing, and exits not-ready. This is the same rule the matcher
already applies to disagreeing signals — *two that disagree are a finding in
their own right and propose nothing* — extended to config-vs-SB disagreement.
A human deletes the line or fixes the row; nothing resolves itself.

The general lesson for this feature: **any hand-written assertion about SB must
be re-checked against SB on every run.** A config list that is only read, never
validated, decays silently into wrong answers.

### Leaves that are not caves

`find_leaf_folders` calls any folder with no subfolders a cave's folder, which
is right for the intake tree but not universally: `!!!Ekspedicija
Veprinac_2026/primjeri` is sample material (user, 2026-09-19). Nothing about
such a folder distinguishes it, so it is config — `intake.ignore_folders`,
fnmatch patterns like `photos.ignore_filenames`, matched against the folder
name, or against the path under the intake root when the pattern contains a
separator (so one group's `primjeri` can go without ruling out every folder of
that name).

They are **flagged, not dropped**: `find_leaf_folders` still returns them with
`LeafFolder.ignored`, and the run names every one it skipped. The same reason
`photos.ignore_filenames` reports rather than drops — a pattern that quietly
swallowed a real cave folder would otherwise be invisible, and the cave would
simply never appear in the one list that is supposed to be a to-do.

### One folder, several caves

`vrazji prolaz 2kom` holds two caves — *VP1* (051-807, RB 1457) and *VP2*
(051-801, RB 1458). A leaf folder is one cave's pre-SUE working identity, so
there is no prefix that can be correct for it, and no automatic rename is
possible. `intake.split_folders` (fragment → list of Redni brojevi, user
2026-09-19) records what is inside; the run marks it `SPLT`, prints the
`SB_<broj>_<Ime>` name each half should get, and proposes nothing.

That is the whole life of an entry: it exists to tell a human what to do, and
dies when they do it. `vrazji prolaz 2kom` was split on Drive the same day, both
halves matched on their own names immediately (`VP1` → 1457, `VP2` → 1458), and
the entry was deleted. **Empty is the healthy state for this map** — a line that
outlives its folder is the orphan-config rot described above, just wearing a
different hat.

### The third source: the Liburnija LIDAR sheet

The Veprinac folders are named after row numbers in a Google Sheet,
*Liburnija_pot_speleo_2024* — 396 LIDAR candidates with coordinates, whether
someone checked the point, and for the ones that turned out to be caves, a name
and a **plaque number**. That plaque is the bridge: `108_Renata` → sheet row 108
→ pločica 051-723 → SB *LiDAR Kristal 108* (Redni broj 1248). It resolved 14 of
the 15 numbered Veprinac folders.

Two guards keep it from over-reaching. A number only counts when it stands on
its own — at a separator or after a lone LIDAR marker letter (`lisina L366`) —
and two digits minimum, because `Mune_Nat4_Natalija` otherwise offers the "4"
inside "Nat4" and matches sheet row 4 (*Integral*, somewhere else entirely; a
false positive caught on the first live run). And the row must carry a plaque
that exists in SB, so numbers from other schemes simply fail to resolve.

The sheet is cached as CSV under `example/` (gitignored) and read read-only:
`intake/liburnija.py`. Wiring it in as a real source — people do enter data
there — is a later architecture decision.

**An unresolved folder means a new cave.** Confirmed by the user: the caves in
these folders were mostly never entered into SB. So the tool reports them as
"no SB row — create one, then re-run", not as a matching failure. **End state
(2026-08-29): 53 leaves = 34 mapped + 19 new entries, nothing unresolved.**

Three findings the mapping surfaced, all settled: two folders held the same
cave twice (`43_Jasna` / `Jasnina jam lidar 43`, `366_Nina` / `lisina L366` —
duplicates deleted, the Venio copies kept); five leaves are empty placeholders;
and sheet row 89 (*Jama na Patuhovcu*) stays out of SB deliberately — another
society explored it.

## 2.1b prefill rules (2026-08-30)

Settled with the user during the prefill build; enforced in `osz/prefill.py`:

- **SB wins.** A computed value (locality finder, DMV elevation) only fills an
  EMPTY cell; a disagreement (kota beyond the 10 m tolerance, an unrecognised
  Najbliže mjesto) is a printed warning, never an override.
- **Never prefilled:** Katastarski broj (the archivist's manual final step),
  Duljina / Dubina (come from the survey process, not SB), Datum istraživanja
  (SB only holds a year; the real date comes from field data).
- **LiDAR flag:** a cave whose name or synonym carries "lidar" (Lidarka, the
  `LiDAR Kristal N` Liburnija convention) had its coordinates and Z produced by
  the LiDAR analysis → `Izvor koordinata` and `Izvor kote ulaza` are prefilled
  as **"LiDAR"**, known in advance — even when the DMV grid disagrees (the
  warning then stays advisory). Any other cave with coordinates gets
  `Izvor koordinata = "GPS"`, the most common source.
- **SB write-back stays human:** `dopune-sb.csv` lists the empty SB cells a
  finder could fill (`Z`, `Najbliže mjesto`, `Lokalitet`); a person pastes them
  into Excel. Nothing writes to SB automatically.
- **The delivery dirs are hand-managed** — people delete PNGs, edit the CSV in
  Excel (which strips zero-padding), drop wrong files. Every staleness check
  lives in the tool (`georef/worker.refresh_reason`): wrong excerpt aspect
  (format migrations), missing CSV rows, unreadable PNGs all auto-refresh on
  the next run; nothing requires a manual cleanup ritual.

**Amendment (2026-10-02) — measured dimensions from the Nacrt.** The "never
prefilled" rule for Duljina / Dubina pointed at *the survey process*; that
process now exists (3N's cSurvey route leaves `<name>_dimenzije.json` in the
cave's intake leaf), so the rule is narrowed, not reversed:

- `osz prefill` reads the **newest** `*_dimenzije.json` in the leaf (as a file
  artifact — no import of 4S or 3N code) and fills **Duljina** ← `l`,
  **Horizontalna duljina** ← `pl`, **Dubina** ← `nvr_m` else `nvr`, and
  **Visinska razlika** ← `nvr_m` + `pvr_m` else `vr` else `nvr` + `pvr`,
  **never less than Dubina** — the same numbers 4S's title block uses, so
  zapisnik and nacrt agree. **Height above the entrance (`pvr_m`) counts
  survey stations only** (user, 2026-10-07): the cave gets a `+` value only
  where a shot is higher than the entrance station; walls drawn above it are
  the shaft mouth or the doline. SB 1325 printed `-10/+9 m` and kept
  Visinska razlika 8 beside Dubina 10 before this; a cave that only goes down
  has the two equal. Cells hold bare,
  unsigned whole metres (the template headers say `(m)`; SB and legacy
  zapisnici record Dubina positive; 4S adds the minus itself). Zero = not
  surveyed → left empty. Source label `nacrt`.
- **The measurement wins** over a value an older OSZ recorded (migration):
  a differing number is replaced and the note says so; a number that rounds
  to the same metres keeps the recorder's text (no churn, no lost decimals).
- **SB still never fills these four cells** — unchanged.
- **Why** (user, 2026-10-02): the two products depend on each other — the
  zapisnik needs the survey's numbers, the survey work happens around the
  zapisnik — so whichever of 3N and 4O runs first, the other needs a later
  update. Re-running `osz prefill` after the Nacrt is that update: it migrates
  the filled zapisnik forward and "postfills" the measured values.
- Fail-soft: no file / unreadable JSON → note, cells untouched;
  `"calculated": false` → filled, with a "provjeri" note. A zapisnik open in
  Word (`~$…` owner file in the leaf) is warned about up front and never
  overwritten — the new document stays in the run dir.

## OSZ backfill → SB rules (2026-08-30)

> **Renamed `osz dopune` on 2026-10-04.** The user wanted *backfill* for the
> other direction — the nacrt's numbers into the OSZ (3N's KORAK 4) — so this
> command took the name of its output, `dopune-sb-iz-osz.csv`. The rules below
> are unchanged; `osz/dopune.py` is the module.

The reverse direction (`cavedossier osz backfill`, renamed from `osz fetch`
2026-09-02), settled with the user the
same day the prefill shipped; enforced in `osz/reader.py` + `osz/backfill.py`:

- **Scope**: only the SB-relevant cells — Broj pločice, Ime objekta/Sinonimi,
  Duljina, Dubina, Datum → Godina/period, Crtali → Autori nacrta. The
  CroSpeleo material (checkbox groups, narrative controls, the Google-Docs
  text variant) is a later stage.
- **Fill-missing, note-conflicts**: an empty SB cell gets a proposal; a
  non-empty cell that disagrees with the OSZ is printed as a difference and
  SB is kept — the operator decides.
- **Name change**: when the OSZ carries a different Ime objekta, the field
  name is the new authoritative one — it replaces SB's, and the old SB name
  (typically a working `LiDAR Kristal N`) moves into Sinonimi, merged with
  any OSZ synonyms; the new name never appears in Sinonimi.
- **Godina convention**: the OSZ's free-form Datum is cropped to SB's style —
  the single year (`"10.05.2025." → 2025`) or `min-max` when several years
  appear (`"12.10.2025. i 3.5.2026." → 2025-2026`).
- **Author conventions**: the OSZ writes full names, SB writes
  initial·dot·surname (`Lovel Kukuljan` ↔ `L.Kukuljan`).
  `core/person_aliases.py` (ported from crospeleo's alias generator) matches
  across the two spellings so an author already in SB is never duplicated;
  new authors are **merged, never dropped** — for queued caves the SB cell
  holds the finder/source, and a later survey legitimately adds people.
- **A control still showing its placeholder reads as EMPTY** (`w:showingPlcHdr`,
  or a literal `⟨…⟩` in the Docs variant) — the grey hint text is not a value.
- **Where the zapisnik lives** (user, 2026-08-30): a cave's filled OSZ is
  filed with its field material — the `SB_<Redni broj>_…` dir in the intake
  tree (`!Za digitalizirat`). `osz backfill` searches there by default
  (preferring a DOCX whose name says osz/zapisnik, refusing to guess among
  several), `--osz-dir` overrides the search root, `--osz` names an exact
  file; the prefilled copy in `osz_prefill_dir` is only a flagged fallback.
- **Which DOCX *is* the zapisnik** — one rule, one function
  (`backfill.pick_osz_docx`, unified 2026-09-01): the canonical
  `SB_<broj>_OSZ.docx` outright, else a lone name saying osz/zapisnik, else a
  lone DOCX; Word lock files and prefill's own `_stari_<datum>` backups never
  count, and only *our* dated marker is excluded (a human's hand-named
  `Zapisnik_stari.docx` may be the real document). The fetcher and the prefill
  migration had grown separate versions of this, and the fetcher's lacked both
  the backup filter and the canonical preference — so **every leaf a prefill
  migration had touched read as ambiguous**, the backup standing beside the
  delivered document as a rival candidate. Found via `photos process 1250`,
  which reported the cave as having no zapisnik while `SB_1250_OSZ.docx` sat in
  the folder. Whatever consumes the locator must also **print its notes**: the
  reason lives there, and swallowing them turns "two candidates, pick one" into
  a flat, wrong "no OSZ".
- **No writes**: the output is `dopune-sb-iz-osz.csv` under `runs/osz/<broj>/`,
  carried into Excel by hand. Exit 1 = something to carry over.
- **Validated** against `osz-template/mockups/v10.2_primjer_811.docx` vs SB 764
  (all 7 fields confirmed identical across conventions) and a simulated
  completed zapisnik for queued SB 1320 (6 proposals incl. the name→synonym
  move; year conflict correctly surfaced, not overridden).

## Prod launchers on the Drive (2026-09-02)

The first productionization slice (ARCHITECTURE §Dev vs prod): `osz prefill`
and `photos process` ship to operators as versioned launchers. Settled with
the user this session; built by `tools/build_prod.py` + `tools/prod_templates/`:

- **One dedicated Drive folder** (user): everything lives in
  `!!!Digitalizacija/SurveyScraper5/` — the two `.bat` launchers, the
  `v<X>/` support dir (`bootstrap.ps1` + `bundle.zip`), the `podaci/geo/`
  cloud copy, `PROCITAJ_ME.txt`, `VERZIJE.txt` (publish log) and `_arhiva/`.
  Contained on purpose: the tool never scatters into the archive root.
- **Versioning is per release, in the filename**
  (`cavedossier_osz_prefill_v1.0.bat`): both commands share one release
  version because they run the same bundle. Publishing a new version moves
  the superseded launchers and v-dirs into `_arhiva/`, so the newest is the
  only one visible — "the latest version is whatever is in the folder".
  A same-version republish is a dev iteration: bootstrap compares
  `bundle.zip`'s mtime to its install stamp and reinstalls when newer.
- **Everything on the Drive is generated** — templates live in the repo
  (`tools/prod_templates/`, ASCII-enforced so cmd/PS 5.1 encoding can never
  bite); hand edits on the Drive are lost by design at the next publish.
- **Install is local, per machine**: `%LOCALAPPDATA%\CaveDossier\v<X>` holds
  the extracted bundle (= FEATURE_ROOT, so `core/config.py`'s
  feature-relative resolution works unchanged), the venv, `runs/`, the local
  `data/geo` and the generated `.env`. A venv must never sit on the Drive
  mount (absolute-path shims break; sync churn) — that rule already cost one
  venv rebuild in dev.
- **`LOCAL_DRIVE_ROOT` is derived, not asked for**: bootstrap probes upward
  from its own location for `!Speleo_baza_SUE_*.xlsm` and writes the machine
  `.env` (plus `SB_SANDBOX_PATH=sb-fallback/SB_kopija.xlsm`, so the LIVE-first
  fallback copy works for operators too). Probing beats counting path levels
  — it survives the SurveyScraper5 folder being moved within the archive.
- **System Python, guided** (user): the launcher requires Python 3.11+ and,
  when missing, prints the one-time install instructions (python.org /
  winget) instead of bundling a runtime. Deps are pip-installed from PyPI at
  first run — internet is needed once per machine, and the message says so.
- **`[karta]` stays dev-only** ~~(v1.0/v1.1)~~ — **superseded by v1.2 the
  same day** (see below): the user chose operator self-sufficiency over the
  lighter setup.
- **Geodata is a cloud copy, not a download** (ARCHITECTURE's own
  suggestion): publish syncs the runtime subset of `data/geo` — the four
  GeoPackages + `el_cov_index.gml` + `dem/` tiles, ~280 MB — into
  `podaci/geo/`; setup robocopies it locally (`/XO`, so an interrupted copy
  heals on the next run). `inspire_au/` + `INSPIRE_AU.zip` (~770 MB) are gpkg
  build material and never ship.
- **Validated live** (2026-09-02, this machine as the operator): first
  double-click path end-to-end (Python detect → bundle extract → venv → pip →
  geo copy → `.env`), then `photos process 1220 --dry-run` (correct plan, LIVE
  banner, diacritics intact) and `osz prefill 1320` (11 fields, excerpt
  reused, DOCX delivered to the intake leaf) — both through the published
  bootstrap on the Drive, exit 0.

**v1.1 (same day, after the user's first real operator run):**

- **Per-run log** — every run mirrors all output (setup, pip, robocopy, the
  command, stderr) into `%LOCALAPPDATA%\CaveDossier\logs\<command>_v<X>_<ts>.log`
  and prints the path at the end; newest 60 kept. This is the debugging
  channel for runs on other people's machines — the operator sends the file.
  Native calls go through a tee helper with `$ErrorActionPreference =
  'Continue'` (under `Stop`, PS 5.1 turns redirected native stderr into
  terminating NativeCommandError).
- **Console font** — the first run opened in a tiny raster font that also
  mangles UTF-8 glyphs; bootstrap now sets Consolas 20 on its own window via
  `SetCurrentConsoleFontEx` (fail-soft; ignored under Windows Terminal).
- **Missing-excerpt message names the step, not the module** — without the
  `[karta]` extra, prefill said "Georef tijek se srušio: No module named
  'playwright'". It now skips the attempt and tells the operator to have the
  dev run `cavedossier karta <broj>` and re-run prefill
  (`osz/prefill.py::_ensure_karta` probes for playwright before starting).
  With v1.2 installing `[karta]`, this path remains the degradation for a
  machine whose browser download failed.

**v1.2 (same day, user decision — karta on operator machines + diacritics):**

- **Operators collect the isječak karte themselves**: setup installs
  `[karta]` + Chromium (~150 MB, one-time; a failed download is a warning,
  not fatal), and the generated `.env` carries the shared society georef.hr
  login — injected into `bootstrap.ps1` at build time from the dev `.env`,
  never committed. Rationale: prefill becomes fully self-sufficient (no
  "javi razvijatelju" step); the server-side save cost is identical wherever
  the flow runs; the per-run logs now make remote browser failures
  debuggable. Validated live: v1.2 first run on this machine fetched SB
  1087's excerpt from georef.hr and delivered it to `!!Isječci karte`.
- **Regression found and fixed by that validation** (`_karta_newly_embedded`,
  `osz/prefill.py`): `_content_unchanged` compares text cells only, so when
  the excerpt arrived AFTER the first delivery, the re-run declared the old
  document "netaknut" and left it holding the template's 1.5 KB placeholder
  image. `unchanged` now also requires the old DOCX to carry an embedded
  excerpt (any `word/media/*` member > 20 KB) whenever this run has one to
  embed. Verified: re-run backed the old file up as `_stari` and delivered
  the document with the real 410 KB `SB_1087.png`; the next re-run is
  untouched again.
- **`PROCITAJ_ME.txt` is real Croatian** (user: "does not contain
  diacritical signs") — written as UTF-8 with BOM so Notepad reads č/ć/š/ž/đ
  correctly. The ASCII enforcement stays for `.bat`/`.ps1` only, where
  cmd/PS 5.1 encoding is the actual hazard; console messages in the
  bootstrap deliberately stay diacritic-free ASCII.

**v1.3 (same day, user: "nothing seems to be going on after inserting the
number"):**

- **The silence had two causes.** The waiting indicator was the visible ask —
  but the real regression was that v1.1's logging redirects the CLI's
  streams, so Python switched to block buffering and held ALL output until
  exit; v1.0 had streamed because it wrote straight to the console.
  `PYTHONUNBUFFERED=1` (set once, so pip streams too) restores live lines.
- **The waiting snake**: `Run-Logged` now runs commands via
  `System.Diagnostics.Process` with polled `ReadLineAsync` readers (no PS 5.1
  eventing); whenever no line has arrived it animates an ASCII `~~o>` crawl
  in place and wipes it the moment real output (or the end) comes. Every
  line still reaches both the console and the run log; the snake itself is
  never logged.

## 2.1e sastavnica — the Illustrator branch (2026-09-19)

The full rationale, the measured template geometry and the eight user decisions
live in their own note, [sastavnica-design.md](../stages/4S-sastavnica/docs/sastavnica-design.md). Three
things settled here are cross-cutting and belong in this record:

- **It is a module, not a feature.** The Illustrator drafting route is a new
  *branch of the pipeline* ([ARCHITECTURE §Two routes to the
  Nacrt](../ARCHITECTURE.md#two-routes-to-the-nacrt--csurvey-and-illustrator)),
  but the code that serves it reads SB through `SBReader`, the cave's leaf
  through `intake.scanner`, the zapisnik through `osz.reader` and the
  coordinates through `geo/`. A separate feature could not import any of that —
  features integrate via artifacts, never imports — so `sastavnica/` sits
  beside `osz/` and `georef/`. A new pipeline branch does not imply a new
  feature folder.

- **A delivered file is recognised by a metadata stamp, not by its name.** The
  user's rule was "refuse on collision", which alone would refuse every
  ordinary re-run. Stamping the PDF (`sastavnica.prefill.STAMP`) separates our
  own output from anything else under that name — and because an Illustrator
  re-save replaces the producer, the same one rule protects a sastavnica the
  drafter has already worked on. Reusable idea for any other generated
  deliverable that lands where people also edit.

- **Author cells are printed in the drafter's abbreviated form**
  (`Dario Maršanić` → `D. Maršanić`), via the existing
  `core.person_aliases.to_sb_shorthand`. On a map this is not cosmetic: full
  names shrank a three-person Ekipa cell to 6.25 pt where the drafter's own
  form sits at 9.5 pt.

- **A PDF can carry a second, invisible copy of itself.** Illustrator's
  *Preserve Illustrator Editing Capabilities* export embeds the whole `.ai`
  under the page's `/PieceInfo`, and Illustrator opens THAT in preference to
  the page content. Editing only the page content therefore produced a file
  that was correct in every PDF viewer and wrong in the one application it was
  made for. Generalisable: when a generated document is meant to be opened in
  the authoring application, check what that application actually reads — and
  strip any round-trip payload. Here it was also 80 % of the file size.

Building it surfaced a **pre-existing bug in `core/people.py`** worth recording
because it fed the izjava gates, not just this tool: the author-cell separator
treated the conjunction "i" as merely word-bounded, so it matched the *initial*
of every author whose first name starts with I — `I. Dujmović` split into
`. Dujmović`, `I.Dujmović` into `.Dujmović`. Every Ivan/Ivo/Igor/Iva/Ines in an
author cell silently lost their initial on the way into name resolution. A
conjunction now has to stand between spaces. Regression test:
`tests/test_people.py::test_conjunctions_split_only_when_they_stand_alone`.

## The dashboard — `cavedossier gui` (2026-09-24)

The user asked for one place to open the latest SB, a tab per stage with the
3N commands ready to run, and a "current SB" selection that every command
follows. It should work for real, and double as a rough blueprint of the
future GUI. Settled in the same session:

- **A local server, not a static page** (user). A static HTML file can only
  copy commands and link to files. Browsers will not run programs, and they
  handle `file://` links to `.xlsm`/`.csx` badly. A stdlib `http.server` on
  127.0.0.1 can open files in their own apps and run tools with live output.
  Its JSON API is also shaped like the surface a real GUI needs (state, caves,
  catalog, jobs, open), so the next step is to swap the front end and keep the
  API.
- **"The SB I am working on" is the cave, its Redni broj** (user), picked from
  the `SB_<broj>_…` intake leaves: those are the caves actually in work. Free
  entry of any number still works for commands that need only the number.
  Choosing between workbook versions is not a selector: the live workbook
  comes from `config.yaml`, and the page only *warns* when Drive holds a newer
  `!Speleo_baza_SUE_v*.xlsm` than the config names. Reading a different
  workbook stays an `.env` decision (`SB_WORKBOOK_PATH`), as before.
- **Writes ask first** (user). One click for read-only and dry-run runs. A run
  that writes to Drive, to the cave's folder or to georef.hr gets a confirm
  dialog, and the server refuses it (409) without `confirmed`. The API is the
  contract, and the page's dialog is only its front. Output that lands only in
  `runs/`/`sb-sync/` does not count as a write: every command leaves a run dir.
  An option can flip a run either way: `safe` (`--dry-run`, `--local`) or
  `unsafe` (`--apply`). A "don't ask again for this action" tick lasts only
  while the page is open.
- **Croatian UI, English code** (user), matching the `.bat` kit and `prod/`.
- **One catalog drives everything.** `gui/catalog.py` lists each action with
  its argv template. The page renders from it and the server builds argv only
  from it, with no shell, so a button can never run anything not written
  there. A `{file}` must be one of the cave's own files of the step's kind
  (`_pp` for KORAK 2, `_lt` for 3a…). A test parses every CLI action through
  the real `build_parser()`, so a renamed flag fails the suite instead of
  leaving a dead button.
- **The 3N tools stay unchanged.** They ask questions on stdin (the `--sb` file
  menu, the layout menu). The job runner keeps stdin open and the page has an
  answer box, so the page drives exactly what the `.bat` kit drives. Passing
  an explicit file avoids the file menu altogether.
- **Token + localhost.** Any web page open in the same browser could POST to
  `127.0.0.1`, so every API call must carry the random token baked into the
  served page. `open` is limited to paths under Drive, the workspace and the
  repo.
- **Stdlib only.** It runs in the base install on any machine the CLI runs on.
  The front end is plain JS with no build step.

Validated 2026-09-24 against the live Drive: 70 cave leaves listed, SB v3.0
LIVE with v2.4 seen as older, SB 1220's leaf classified correctly, a 3a
`--dry-run` on its `_lt` run from the page, `geo locate 1220 --offline` streamed
and logged, and the unconfirmed-write / foreign-file / missing-token refusals
checked over HTTP.

### Round 2 — one cave's work is a graph, not a line (2026-10-02)

The user's review of the first dashboard settled these:

- **The order of stages is not the order of work.** Do 3N first and the
  composed Nacrt's title block lacks everything the OSZ would give it. Do the
  OSZ first and it lacks Duljina/Dubina, which only the survey measures. So
  either way one side needs a later update (user). The answer is not a better
  fixed order but a **dependency graph of artifacts** (`gui/workflow.py`).
  Each step knows its output files and input files. An output older than an
  input, or an OSZ whose Duljina disagrees with the dimensions file, is
  **stale**, and the step's own action refreshes it. "Postfill" is therefore
  not a new tool. It is re-running the step whose inputs moved:
  - **OSZ ← survey:** `osz prefill` now takes Duljina / horizontalna duljina /
    Dubina / visinska razlika from `_dimenzije.json` and keeps the filled
    content, so re-running it after 3N adds the measurements
    ([amendment](#21b-prefill-rules-2026-08-30)).
  - **Nacrt ← filled OSZ:** `cavedossier nacrt` (3c) already rebuilds its
    sastavnica from SB + the leaf's filled OSZ + the dimensions every run, so
    re-running 3c after the OSZ is filled is the whole postfill.
  The recommended working order this produces: automatic steps first (karta,
  OSZ prefill), then the two pieces of human work **in parallel** (fill the
  OSZ in Word, draw in cSurvey), then the merge (OSZ ← lengths, 3c), then
  photos and checks.
- **Where 4S sits.** On the cSurvey route the sastavnica is not a late step: it
  is built inside 3c. As a stage of its own it serves only the Illustrator
  route (B), which branches off at the same point as 3c. The nav therefore
  lists 4S right after 3N, and the workflow marks it optional. The repo labels
  (`3N`, `4S`) are left alone. Renumbering is a repo-wide change and a
  separate decision, and the GUI order no longer depends on the digits.
- **Done is green, next is gold, stale is amber** (user asked for done steps to
  be visibly green so "where am I" reads at a glance). The brand is gold
  `#EBAF01` with the user's 50–950 scale; state colours stay separate from the
  brand so a gold button never reads as a status.
- **Icons** for every Drive folder and stage are one inline SVG sprite
  (`static/index.html`), stroke-only and `currentColor`, so they theme with
  the page and carry over to a real GUI unchanged.
- **4F: photos visible and deletable** (user). Deletion is always recoverable:
  the shell's "allow undo" sends a local file to the Recycle Bin, and on the
  Drive folder deleting moves the file to the Google Drive trash (30 days).
  Only photos of the current cave, only after a confirm, and the server
  refuses an unconfirmed or foreign path.
- **5O per cave** (user): `people check --broj N`, and the 5O/5D tabs draw the
  same `view_for_serial` data. `report` and `sb inspect` got `--broj` because
  the dashboard knows the Redni broj while the intake folder name differs from
  SB's (`Platak-Hrđava špilja` vs `Hrđava špilja` made `report --cave` fail).
- **cSurvey needs no installation.** `C:\csurvey64` is an unzipped folder (no
  uninstall entry). A copy elsewhere drove `csurvey_driver.py dimensions`
  headless in 5 s (2026-10-02). So one copy on the shared Drive can serve
  every operator. The user put it at `!!!Digitalizacija/Software/csurvey64`
  (round 3); `csurvey_driver.py` and the dashboard look there after
  `CSURVEY_DIR` and before `C:\csurvey64`. Mark it "available offline" in
  Drive so the DLLs are not streamed on every start.
  **From `G:` the headless bootstrap needed one change:** .NET Framework's
  `Assembly.LoadFrom` zones the Drive path as remote and refuses with
  `0x80131515`; `csurvey_headless.ps1` now uses `UnsafeLoadFrom`, which skips
  only that zone check. Verified 2026-10-02: `dimensions` and `print` (plan +
  profile PDFs, 22 s) both run from the Drive copy, and the local copy is
  unaffected.
  **Opened by hand from `G:`, cSurvey crashes (found 2026-10-12):** the
  window's sign gallery loads every gallery SVG through a *lowercased* full
  path (`cCliparts.vb:388`, `sFilename = Filename.ToLower`), and Google
  Drive's `G:` filesystem is case-sensitive in folder names
  (`speleo baza sue` ≠ `Speleo baza SUE`; the shortcut id itself resolves
  either way) → "Could not find a part of the path …\signs\acqua.svg".
  Headless `print` from the Drive copy is unaffected (ss5 plain + themed,
  2026-10-12). **Settled (user, 2026-10-12): KORAK 0 copies the Drive's
  cSurvey to `%LOCALAPPDATA%\CaveDossier\csurvey64`** (`csurvey_local.py
  install`, ~175 MB, 26 s here) and puts a "cSurvey" shortcut on the desktop;
  it copies again only when the Drive's `cSurveyPC.exe` changes (size +
  mtime stamp), so updating cSurvey stays "replace it on the Drive". The
  driver and the dashboard prefer the local copy, then the Drive, then
  `C:\csurvey64`.
  **The local copy is the standard, not a stopgap (user, 2026-10-12)**, also
  once cSurvey is fixed upstream ([upstream/0001](../stages/3N-nacrt/upstream/0001-gallery-path-case/PR.md)):
  it starts without streaming ~600 files from Drive, works offline (field
  laptop, Drive not running), avoids .NET treating the Drive as a remote
  zone (the `UnsafeLoadFrom` workaround above), and a cSurvey replaced on
  the Drive never changes under a running session — the copy is swapped
  only while it is closed. It is fully automatic: KORAK 1, 2 and 3 run
  `csurvey_local.py ensure` (silent when current, copies when missing or
  older); KORAK 0 `install` also adds the desktop shortcut and registers
  `.csx`/`.csz` (per user, HKCU, never taking them from another program)
  to open with the local copy as `filename="%1"` — a bare path is
  lowercased by cSurvey too (`cCommandLineParameters.vb:142`, same report).
  Cost: ~175 MB per computer.
- **Bind the port exclusively.** `http.server` sets `SO_REUSEADDR`, which on
  Windows let two dashboards listen on 8790 at once: the old one answered
  and the next-free-port fallback never fired. The server now binds with
  `SO_EXCLUSIVEADDRUSE`.

### Round 3 — queue, map, docs (2026-10-02)

- **The photo queue is surfaced, never auto-pulled.** The user doubted anyone
  ever looks in `!!Fotografije ulaza za istražit` — rightly: 54 photos for 34
  caves were waiting, three of them for caves that already had a working
  folder. A warning now appears at the moments a cave gets its folder
  (`osz prefill`, `intake map --apply`), on Pregled (every queued cave), in the
  picker (📷), in the cave's workflow (the photo step becomes "pull them") and
  in 4F (the queued photos as a gallery). Moving stays a confirmed action:
  `pull-staged` moves files out of a shared folder, so it is not done as a
  side effect of creating a folder.
- **Photos are never cropped** in the gallery (portrait entrance shots lost
  their subject): letterboxed inside a fixed-height box.
- **READMEs belong to the app**: a "Dokumentacija" sidebar group renders the
  current stage's README and the project docs in-page (a small DOM-built
  Markdown renderer; no `innerHTML`, so a doc cannot inject markup). Dev only.
- **Legends go in hover balloons** (5O's ✓/~/✗/? key), not in running text.

### Round 4 — an explicit folder step, and fast actions (2026-10-02)

- **Creating the cave's folder is its own command** (`intake create`, 1T).
  The user could not find "SB dir creation", because there was none: the leaf
  was a side effect of `osz prefill` / `photos pull-staged`. The new command
  uses the same naming function, so the three can never disagree, and it
  reuses any existing `SB_<broj>_` leaf.
- **★ Brze radnje = recipes over the catalog, not new tools.** A recipe is an
  ordered list of existing catalog actions with preset options
  (`catalog.RECIPES`). The server builds each step exactly as a single run
  would, and the writes of all steps are confirmed once, together. Steps run
  as one job with one log. A failure (exit 2+, the CLI's 99) stops the chain;
  0/1 never do, since they mean "done / not ready yet". Steps that may
  legitimately fail without spoiling the rest (karta: georef.hr down; photos:
  none yet) are `keep_going`. A "queued" step is dropped when the cave has
  nothing in the queue.
- Building it exposed a log race: the output thread and a stdin echo appended
  to the same run log through separate handles, and on Windows one overwrote
  the other. Log writes now share the job's lock.

### Round 5 — the picker reaches all of SB (2026-10-02)

- The browser's `<datalist>` only lists entries matching what is already in
  the box. With a cave selected, that left the user with one option and a
  dropdown that looked broken. It is replaced by a custom combobox that opens
  with every folder and filters as you type.
- **A cave is chosen from SB, not only from folders.** ★ *Novi objekt* exists
  to start caves that have no folder, so the picker searches every SB row with
  a Redni broj (1460 on the live SB, read in ~3 s and cached until refresh).
  Folders in work are listed first, and other rows are marked "nema mape".
  Names shown and passed to name-based commands are SB's own, not the folder's
  longer name.

### Redni broj must be unique, or nothing is numbered (2026-10-02)

Three SB rows shared 1458 (VP2, Ona mala špilja, Brložnik1): a new row had
copied the number above it. The number is a cave's working identity (folder
prefix, file names, every `--broj` command), so a duplicate silently merges
two caves. Only the stale-override guard stopped a second `SB_1458_` folder.
Now `core.matching.duplicate_serials` is checked by `intake map` (listed;
`--apply` skips those folders) and `intake create` (refused), and the dashboard
shows the clash on Pregled. The fix belongs in SB and is made by a person; the
tools only refuse. Resolved the same day: the user renumbered the rows to 1459
and 1460, the `intake.new_entries` line was dropped, and the folder became
`SB_1459_Ona mala špilja_Mileni`.

### SB reads must release the file (2026-10-02)

The user could not save the live SB in Excel ("sharing violation"). The
running dashboard held the `.xlsm` open: `SBReader` opened it with
`pd.ExcelFile(...)` and never closed it. In a one-shot CLI run the handle dies
with the process. In a long-lived server it waits for garbage collection, which
may never come. The loader now opens the workbook once inside a `with` block.
Regression test `test_reading_releases_the_workbook` renames the file right
after a read with GC disabled; it fails on the old loader. Rule for any
long-running process (dashboard, a future GUI): **every workbook handle is
scoped**, because the live SB is a file people save while tools run.

### Round 6 — the sastavnica is a page of the Nacrt (2026-10-03)

4S moved under 3N in the nav, a sub-page beside *Mapiranje simbola* (user,
2026-10-03). The sastavnica is the Nacrt's title block whichever route draws the
map - on the cSurvey route KORAK 3c composes it, on the Illustrator route the
drafter gets it prefilled - so it has no life of its own in the working order.
`Stage.parent` carries the nesting; the stage keeps its label, its actions, its
README and its workflow step, only the nav changed. The OSZ ← izmjera step in
*spajanje* now also waits for Broj / Širina / Visina ulaza when the finisher
witnessed the entrance (project 0005).

## 3N entrance: surface legs (2026-09-24)

Settled by the user on SB 1220 (Hrđava špilja), where the shot 4 → 5 is flagged
*Surface* and *Exclude from calculation* in cSurvey.

- **A station that only flagged shots reach is not part of the cave.** Flagged
  means surface, exclude, splay, cut, duplicate or calibration. Such a station
  can't be the highest station, can't be matched to the entrance sign, and
  doesn't count towards height or depth. Before this, station 5 (0.97 m above
  everything else, out on the surface) became the entrance.
- **The cave end of a surface leg is the entrance.** This outranks both the
  highest station and the drawn sign. If there are several surface legs, the
  sign picks the main entrance, then the highest station does; either way the
  finisher warns.
- **An entrance sign drawn at a surface station points at its leg's cave
  end.** Surveyors draw the sign where they stood outside: on SB 1220 it sits
  1.22 m from station 5, and it counts for 4.
- **Length needs no rule of ours.** cSurvey already leaves excluded shots out of
  the total length (cSurvey/cSurveyPC/Calculate/cCalculate.Plot.cSpeleometrics.vb:77),
  and `csurvey_driver.py finish` recalculates before it reads the numbers.
  Depth follows from the entrance the finisher sets.

Code: `cave_station_names`, `surface_links` and `decide_entrance` in
`stages/3N-nacrt/production/tools/nacrt_finish.py`.

## 3N scale bar: beside or under the plan (2026-09-24)

On SB 1220 the 10 m scale bar was cut at the A4's right edge. The printed plan
shows why. cSurvey centres the page on the cave alone. The compass is forced to
design affinity *Extra* (cSurvey/cSurveyPC/cItemCompass.vb:313), and
`GetDesignVisibleBounds` counts only *Design* items (cSurvey/cSurveyPC/cLayer.vb:398).
The bar didn't count in practice either. So anything placed beside a wide plan
simply runs past the edge of the paper.

- **Two places, chosen per cave.** *Beside* is the original place: the bar
  1 m right of the plan, level with its lowest point. *Under* puts the bar
  below the plan, right-aligned with its right edge, or centred under it when
  the plan is narrower than the bar. The north arrow stays above the bar's
  middle in both.
- **A place must keep everything on the printed page.** `gadgets_on_page`
  simulates cSurvey centring the bare plan at the chosen scale, inside the
  10 mm margins with 3 mm of slack. Any place that crosses them is dropped.
- **Of the places that fit, the larger scale wins; a tie keeps *beside*.**
  SB 1103 is a tie and stays beside, at 1:100 stacked. SB 1220 goes under,
  because beside at 1:200 crosses the edge. SB 1256's geometry goes under,
  because there it keeps 1:100 where beside forced 1:200.
- **Measured sizes.** The arrow plus its `N` at `cs=2.00` is 2.5 m in design
  units (12.4 mm at 1:200 on the SB 1220 print), since cSurvey sizes it in the
  map's own units. The bar's labels hang about 1 m below the bar.
- **Sizes follow the plan's scale (user, 2026-12-01).** Everything is drawn in
  design metres, so at `cer-1p`'s 1:500 the arrow printed at 40 % of its
  1:200 size and the labels were unreadable. The user asked for the labels to
  be at least twice as large and the arrow at least 50 % larger.
  `gadgets(scale)` now turns printed millimetres into metres for the plan's
  scale:
  - **Arrow:** about 18.6 mm (arrow plus `N`), never below `cs` 3.00
    (1.5 × the old 2.00), so it is 37 mm at 1:100.
  - **Bar labels and the arrow's `N`:** the `textsize` factor nearest to
    scale/125, at least 2×. That is 2× at 1:100–1:250, 4× at 1:400–1:500 and
    8× at 1:1000.
    - The compass needs `utsc="0"`. Otherwise its `textsize` scales the arrow
      too.
    - `ucst="1"` was tried and rejected: it multiplied the `N` by `cs`, and
      the `N` came out huge.
  - **Bar length:** the longest of 5/10/20/50/100 m that prints within 55 mm,
    with five ticks and labels at both ends: 5 m at 1:100, 10 m at
    1:200–1:250, 20 m at 1:400–1:500.
  - **Gaps:** 5–6 mm on paper.

  Checked on a cSurvey print of `cer-1p` at 1:500.

Not covered: the profile's Dislivello label, which sits right of the floor, is
also outside cSurvey's centring. It has not been cut so far.

Code: `gadget_anchor`, `with_gadgets`, `gadgets_on_page` and `place_gadgets`
in `stages/3N-nacrt/production/tools/nacrt_finish.py`.

## 3N entrance dimensions: splays first, walls as fallback (2026-10-02)

The OSZ's *Širina ulaza* and *Visina/duljina ulaza* can be read off the finished
survey at the station `decide_entrance` picks (project
[0005](../stages/3N-nacrt/projects/0005-entrance-dimensions/brief.md)). Four rules,
settled by the user on the SB 1220 / SB 1103 feasibility run:

- **The surveyor's splays come first.** They were shot at the entrance on
  purpose. The open question is which of many: per direction (left, right of
  the passage axis in the plan; up, down in the profile) the splay **best
  aligned** with that direction wins, within a 40° cone, and its length along
  the direction is the measure. An up splay with no down splay means the
  station stands on the floor (down = 0).
- **The drawn walls are the fallback**, measured at the **narrowest point**
  within 0.5 m of the station on the cave side of it (outward, the drawn porch
  converges toward the surface and would fake a narrower opening). A drawn wall
  beats a fill edge. A Borders item is several `B` sequences; cSurvey strokes
  each alone but fills the item as one polygon with straight joins between
  sequences (cSurvey/cSurveyPC/cItemFreeHandArea.vb:193-195), so an undrawn
  ceiling shows as such a join - accepted only when shorter than 5 m, since the
  item's closing join can cross the whole cave.
- **A pit is two plan extents, small × large.** The opening is a hole in the
  plan: the min and max extents (Feret) of the splay cloud from the rim station,
  the wall footprint around it as fallback. *Širina* takes the smaller number,
  *Visina/duljina* the larger; 1 × 2, never 2 × 1. For a horizontal entrance
  width is the plan and height the profile, never swapped.
- **One decimal.** Tenths of a metre, not whole metres (user, 2026-10-03, reversing
  the first call for whole metres).

Measured: SB 1220 (horizontal, station 4) 0.57 × 1.37 m from splays 4(71),
4(72), 4(80), walls 0.63 × 1.49 → **0,6 × 1,4**. SB 1103 (pit, station 2)
1.08 × 1.71 m from twelve splays, walls 1.39 × 4.42 (the footprint, too wide) →
**1,1 × 1,7**.

- **The cave's type comes from the registry, not from geometry (2026-10-03).** Kilavčeva
  pljeskavica is a pit whose rim station has a 35° first shot and seven flat splays
  across the hole - by geometry alone it reads as a horizontal entrance (SB 1220's
  entrance slope is steeper). So *jama* vs *špilja* is taken from SB / the OSZ's
  *Vrsta objekta*; the geometric test (first shot ≥ 60°, or a third of the splays
  diving) is only the fallback, and a disagreement is reported.
- **Two entrance signs that disagree: the one on the highest station wins
  (2026-10-03).** Tavnjak (Mune): the plan's sign was attached to a ledge station
  20 m down the shaft, the profile's sign and the highest station agreed on the rim;
  the user confirmed the rim. `decide_entrance` still takes the plan on disagreement -
  to change in phase 3 (backlog).
- **No size without a witnessed entrance (2026-10-03).** The entrance sign (or the
  finisher's flag, a surface leg, or the operator's word) is a requirement for the
  entrance size; a station picked only because it is the highest is a guess and gets
  the warning "nacrtaj znak ulaza" instead of a number. The highest station is right
  more often than not (krk_27, krk_37) but cannot be told apart from a wrong one
  (Tavnjak's ledge) without the sign.

**Where it runs (phase 3, shipped 2026-10-03).** `production/tools/entrance_dims.py`,
called by `nacrt_finish.py` (KORAK 3a) once the entrance station is decided;
the block `entrance_size` goes into the `.layout.json` sidecar, `csurvey_driver.py
finish` (KORAK 3b) copies it into `<name>_dimenzije.json`, and `cavedossier osz
prefill` writes the cells. Three more calls made there:

- **3N measures both readings, 4O chooses.** The toolkit has no SB and no
  zapisnik; the geometric guess (`kind_geo`) travels beside a horizontal reading
  and a pit reading. The prefill takes the kind from the zapisnik's ticked
  *Vrsta objekta* (SB has no type column): *jama*, *špilja s jamskim ulazom*,
  *jamski sustav* → pit; *špilja*, *jama sa špiljskim ulazom*, *špiljski sustav*
  → horizontal; nothing or both → the geometric guess, and it says so in a note.
  Because the old OSZ is read after the dimensions, the choice is redone once
  its ticks are known.
- **Broj ulaza = the plan's entrance signs, counted by station** (user,
  2026-10-03); profile signs only when the plan has none; surface legs when there
  is no sign at all; else the cell stays empty. The profile's sign repeats the
  plan's and, on Tavnjak, sat on another station - so the plan alone counts.
- **How a reading was obtained stays in the block.** The finisher's own warnings
  carry only what needs the operator: rule 5 ("nacrtaj znak ulaza") and a station
  no shot touches. The pit reading of a horizontal entrance is always a little
  lame and would otherwise warn on every cave.
- **One decimal with a comma** in the cells (`0,6`), two decimals in the JSON.
  The old-OSZ comparison (`_same_measurement`) compares such cells at a tenth.
- **Two entrance signs that disagree** are now settled in `decide_entrance`: the
  sign on the highest station wins, else the plan. And `read_stations` takes the
  profile distance from `<tcon><p>` (the direct `<p>` always says `d="0"`).

Validated on the eleven-survey corpus (project 0005 brief §3) and live on SB 1220.
Tests: `stages/3N-nacrt/tests/test_entrance_dims.py`, the tie-break tests in
`test_nacrt_finish.py`, the entrance tests in `stages/4O-osz/tests/test_osz_prefill.py`.

**KORAK 4 — the numbers go into the OSZ from the Nacrt's side (2026-10-04).** The
dashboard works 4O first, then 3N; a second full `osz prefill` after KORAK 3b meant
walking back a page and redoing geo lookups and the excerpt for nothing. Three
placements were weighed: a 3N step that writes only the measured cells into the
existing zapisnik; a link from 3N to 4O with the prefill split in two (rejected:
the operator still jumps pages);
keeping the full rerun (rejected: it redoes everything to change seven cells). The
user chose the first and, the same day, the name: `cavedossier osz backfill <broj>`
(built as `osz izmjera`; the former `osz backfill`, OSZ → SB, became `osz dopune`).
4O owns the code, 3N owns the step; it opens the OSZ in the leaf, writes Duljina / Horizontalna duljina / Dubina /
Visinska razlika and Broj / Širina / Visina-duljina ulaza with the prefill's own
precedence, keeps the old file as `_stari_<datum>`, refuses a document open in Word
and does nothing when nothing changes. The full prefill still writes the same cells
when the dimensions file exists, so either order ends the same. The dashboard's
*spajanje* step is now 3N's KORAK 4 (after 3c); its sidecar records the OSZ's mtime
before and after, so a KORAK 4 write does not make 3c stale (3c reads the same
numbers from the dimensions file) while a later hand edit still does. The kit
carries `csurvey_4_upisi_osz.bat`, which calls the `cavedossier_osz_backfill` launcher
beside it.

## 3N predefined cSurvey settings: file vs app (2026-10-03)

Whoever opens a survey in cSurvey during 3N should get the same settings
without touching anything. cSurvey keeps settings in two places, so there are
two channels. The explainer is
[csurvey-settings.md](../stages/3N-nacrt/production/csurvey-settings.md).

- **File settings** (design properties inside the `.csx`) stay where the red
  centerline already was: `tdx-mapping.json` → `postimport`, written by KORAK 2
  into every `_lt`. A new open-ended `postimport.designproperties` (name →
  `{type, value}`) makes any further scalar property a JSON edit instead of a
  code change. They are preferred wherever cSurvey offers a choice, because a
  file property overrides the app setting and reaches every computer.
- **App settings** (registry, `HKCU\Software\Cepelabs\cSurvey`) get their own
  profile, `csurvey-app-settings.json`, and are **primed once per computer** by a
  new KORAK 0 launcher (`csurvey_0_postavi_csurvey.bat`). The user chose priming
  over re-applying on every open: cSurvey reads the key once at start and writes
  its in-memory copy back on exit (cEditTools.vb:154-201, frmMain2.vb:2678/2903),
  so a value written while cSurvey is closed persists by itself. KORAK 0 refuses
  while `cSurveyPC.exe` runs, since the value would be lost on exit. KORAK 2 only
  **checks** and warns, never writes. A warning instead of a stop, because the
  `_lt` is already made.
- First entry: **pen smoothing switched off** (`pens.smooting` = `"0"`). The
  first plan was to pin the smoothing factor (`pens.smooth`, `tools.smooth`) to
  0.01, cSurvey's floor. The user chose the toggle instead, because it had been
  switched on unintentionally. With it off the factor is never used
  (frmMain2.vb:18970), so the factor isn't set. The list grows as the user
  names settings.

Validated: unit tests over a dict-backed registry; live `show`/`check` against
this machine's registry; the live `apply` stopped with BLOCKED because cSurvey
was open.

- 2026-10-03: **splays on, shown as Rays** in the plan and profile design views
  (user: "by default set Splays on and set to Rays"). These are not design
  properties but attributes on each view's options element
  (`<options><_design.plan drawsplay splaystyle>`, cOptions.vb:1068-1074,
  1205-1211; SplayStyleEnum Points 0 / PointsAndRays 1 / Rays 2, cOptions.vb:424),
  so KORAK 2 got a third file channel, `postimport.viewoptions` (view → {attribute:
  int}). Views are named without cSurvey's leading `_`, because `_` keys are
  comments to the mapping merge. Only `design.plan`/`design.profile`: the export
  views are left as cSurvey has them, so splays don't reach the Nacrt unasked.
- 2026-10-03: **design style Combined** in the same two views (user: "also let
  the design style be Combined by default"): `designstyle` = 2 in
  `postimport.viewoptions` (DesignStyleEnum Design 0 / Areas 1 / Combined 2,
  cOptions.vb:411, 1069, 1206).

## 3N mapping per cave, edited in the dashboard (2026-10-03)

The user wanted the TDX → cSurvey mapping visible and changeable before a
cave's KORAK runs, in the dashboard. Settled:

- **Per cave, never the shared default.** A change made in the dashboard is
  written as `tdx-mapping-objekt.json` into the cave's `SB_` folder, holding
  only the difference from `tdx-mapping.json`. The shared file stays a
  developer/`/publish` change. One person's tweak never changes every future
  cave, and the Drive kit copy can't drift from the repo.
- **The override lives beside the survey, not in the dashboard.** KORAK 1 and
  2 find it themselves, walking up from each file to the `SB_` folder, per file
  in a batch. So the `.bat` kit, the dashboard's buttons and a terminal run all
  agree, and deleting the file is the reset.
- **One merge, in 3N.** `tdx_mapping.py` (pure data, stdlib) is the only place
  the merge and diff rules live. The dashboard loads it from the tools folder
  by path instead of copying it. This is the one exception to "stages share
  artifacts, not imports": a data helper, not an orchestrator.
- **Everything on one page**: symbols, lines and areas (KORAK 1) and the
  centerline, sizes and import switches (KORAK 2). Each part is labelled with
  its KORAK, because a symbol change after import means redoing KORAK 1, the
  import and KORAK 2.
- Pictures are generated (`make_signs_catalog.py` → `tdx-mapping-catalog.json`)
  because their sources exist only on a developer machine. TopoDroid's lines
  and areas are drawn in their own colours, dash and effect.

Validated: tests for merge/diff round trips, per-file isolation in KORAK 1's
module tables and KORAK 2's rules, and the API's save, reset and refusals.
Live: KORAK 1 on a real TopoDroid export with an override (`danger` →
"OPASNO": 15 labels in that cave, 0 in a second cave in the same batch);
KORAK 2 on a cSurvey-saved file (blue polygon from the override, red stations
from the default). The page was driven in Edge: edit, preview, dirty state,
discard.

- 2026-10-07 — shared default: TopoDroid point `mud` → cSurvey `sand` (was `clay`). The user: "let mud (P23) get the
  same symbol as sand (P32)". Takes effect on a fresh KORAK 1 + import.

Same day, on review of the page: the shared default now also colours **station
numbers red** (`PlotTextColor` = -65536, matching the red stations and shots)
and sets the **notes text scale to 1.0** (cSurvey's default 0.5 read too
small).

## 3N wall orientation: merged walls, fixed in KORAK 2 (2026-10-03)

After the import the operator merges each chamber's wall strokes into one cave
border, and then had to hunt for the strokes whose fill join cut across the
passage and press *Revert sequence* on each. Settled with the user
([project 0006](../stages/3N-nacrt/projects/0006-wall-orientation/brief.md)):

- **The merge is the culprit, so the fix runs on merged walls.** Every cSurvey
  Merge runs `ReorderSequences` (`cPoints.vb:1084-1145`), which reverses a stroke
  whenever its far end is nearer — a coin flip at an entrance mouth. Orienting
  the separate strokes beforehand does not survive it (emulated on the user's
  finished items: Golobreška 49 % right unoriented, 26 % pre-oriented).
- **In KORAK 2.** The operator checks the `_pp` import and merges the walls
  before Save As, so KORAK 2 receives merged items. It is on by default
  (`postimport.wall_orientation`, `wall_reorder`), fail-soft, and prints what it
  turned.
- **The cave's side comes from the survey**: points along the in-cave legs, and
  along splays up to the first drawn wall they cross, vote from the side the
  wall can see; a splay ending in the open (the entrance fan) and steep shots
  in the plan count less or not at all.
- **Relative, not absolute.** The majority inside one item is the right way; a
  global "cave on the right" rule (TopoDroid's documented CCW drawing) broke
  items drawn consistently the other way. Only confident minority strokes are
  reversed, and only when the fill's joins get no longer and cross nothing new;
  otherwise the console says *provjeri rucno*. With directions settled, the
  sequence order with the shortest joins is taken when it clearly beats the
  drawn one.
- **Only cave pens** (1, 8, 25, 26) are touched; pit, overhang and chimney lines
  have one-sided decorations, their direction is meaning.

Validated: on Golobreška the result equals the user's hand fix except one
coordinate cSurvey re-rounded on save; Hrčava's profile (a far-end piece merged
last) goes from 35.1 to 7.1 m of fill joins, and the user's own repaired file
is left unchanged; no change in the other 18 files of `csx_entrances`. The
installed cSurvey loads and re-saves the output with every wall point and flag
identical, and a second run changes nothing.

## 3N wall merge: KORAK 2 merges the walls itself (2026-10-03)

Same evening, a step further: the operator should only *check* the walls in the
`_lt`, not merge them ([project 0006](../stages/3N-nacrt/projects/0006-wall-orientation/brief.md)).
Settled with the user:

- **One border per design.** On a fresh import, every open cave-wall stroke
  (cave pens 1, 8, 25, 26, presumed walls included) goes into one cave border;
  each appended sequence keeps its own pen, as cSurvey's own Combine stores it.
  Strokes the survey can judge are turned cave-on-right; the order and the
  direction of the rest are chosen for the shortest fill joins (a greedy walk
  from every start stroke, then relocation; the shortest cycle wins).
- **Left as drawn:** closed strokes (pillars, islands), decorated lines (pit,
  overhang, chimney), and strokes the survey cannot see along at least 30 % of
  their length. The last is how surveyors' deviations stay out: sp7's profile has
  the terrain surface drawn with the wall pen, and the user wants those lines kept
  out of the cave border (surveyors do not always abide by cSurvey's rules).
- **The operator's merge wins.** A design with a border of two or more real
  sequences (each at least 0.5 m) was merged by hand: KORAK 2 does not merge
  there, it only turns and orders (the previous decision). A stray 0.0 m
  sequence (Tavnjak's plan) is not a hand merge. Merging the loose rest beside a
  hand merge was tried and rejected: in 272's plan it fused a separate inner
  contour with presumed walls the user had kept apart.
- Only cave-border **areas** block the survey's line of sight; lines in the
  Borders layer (ledges drawn across a shaft) are inside the cave - letting them
  block hid a whole wall of Sopača's 15 m wide shaft. Sight reaches 15 m.

Validated: rebuilding the user's hand-merged borders from scattered strokes
(random order and direction, 300 trials each) gives the user's result in every
trial except 272's plan (whose hand version keeps a stroke the survey reads as
reversed); cSurvey's own Merge manages 16-50 % on the hard ones. Fresh imports
(sp7 45 + 31 strokes, Sopača 26, Tavnjak 7 + 24, krk_27, bunker) come out as
single outlines, sp7's two surface lines left out. The installed cSurvey opens
and re-saves the merged files with every point and pen identical, a second run
changes nothing, and the PDF print shows no stray lines. Up to 1.7 s per cave.

## Sastavnica Ekipa: the rest of the team, clear of the label (2026-10-03)

**Ekipa credits only the people not already under Crtali or Mjerili.** The
zapisnik's *članovi ekipe* lists the whole trip, so a four-person survey printed
all four in Ekipa — the drafter and the surveyor a second time — and the cell
wrapped. Each person is now credited once on the nacrt (user, 2026-10-03). The
match is on the abbreviated form and diacritic-insensitive, so "Lovel Kukuljan"
in the team drops against "L. Kukuljan" under Mjerili. A team made only of
credited people gets the `/` stub as a known answer, not a "Bez podatka" gap.
Applies to both routes, `cavedossier sastavnica` and 3N KORAK 3c.

**A wrapped Ekipa sits right of its printed label.** One line stands on the
bottom rule, below `Ekipa:`; a two-line block is centred vertically and so
reaches the top rule, where its first line printed over the label (SB 1256's
four-person team). A wrapped block is now centred in the span right of the
label (`Cell.label_x1`, measured 111.83 pt in the blank, plus 1.5 pt). The four
names still fit at the authored 8 pt. Mjerilo's two-scale block keeps the
whole cell: right of its label only 25 pt would be left, too narrow for
`profil 1:200`.

The wrap-right-of-the-label half of this entry was retired the same evening by
template v2 (next entry), whose Ekipa row is one line; the dedup stands.

## Sastavnica template v2 (2026-10-03)

The drafter re-authored the title block (`!SUE_sastavnica_v2.pdf`, Drive
`!!!Digitalizacija`) and asked for everything to follow it. What v2 changed
and what the code now does:

- **Ekipa is a full-width row** (12.6 pt high) with its label on the value's
  line. The value starts right after the label, **left-aligned** as in the
  drafter's example (`Cell.label_x1` + 2 pt, `Cell.align`; user, 2026-10-03,
  after a centred first cut) — the one cell that is not centred. Its baseline is the drafter's own 3.3 pt (`Cell.lift`),
  which centres 8 pt caps in the shorter row.
- **No cell wraps any more.** v1's two exceptions (`render.MULTILINE`: Mjerilo's
  two-scale form, Ekipa below 8 pt) are removed with their code: the drafter's
  five-name example fits the new row at 8 pt, and Mjerilo's label now reads
  *Mjerilo (profil/tlocrt)*.
- **Mjerilo is the bare pair, profile first** — `1:200/1:100`. The 3N kit's
  `nacrt_layout.mjerilo()` writes that form; a dimensions JSON from a pre-v2
  kit (`profil/tlocrt: 1:200/1:100`) is read with the prefix dropped, so caves
  finished before the kit update still compose. The cell starts at the row's
  9 pt although the drafter's example is 8: the example is the two-scale form,
  which shrink-to-fit lands at 8 anyway.
- **New cell Nacrt uredio** ← OSZ `nacrt_uredio` (row 6/17 of the v10
  zapisnik), abbreviated like every people cell. No fallback: SB has no such
  column, and Crtali is not a stand-in because the cave sketcher is often not
  the person who draws the nacrt up. Empty → `?`. Ekipa's dedup still excludes
  only Crtali and Mjerili, as asked; the drafter's own example lists the
  Nacrt uredio person in Ekipa too.
- **The block is 12.6 pt taller** (39.85, 41.46 → 291.43, 154.40 pt); 3N's
  `nacrt_layout._BLOCK_PT` mirrors it, so the drawings' free area starts 1.6 mm
  lower. **v1 is replaced, not kept beside v2**: nothing renders onto v1 any
  more, and the blank, the authored export and the `V1` map are in git history.

Validated: the drafter's own sixteen example values rendered through the new
map reproduce the authored v2 to the eye (every size the drafter chose, every
value centred within 0.25 pt but Ekipa), and `cavedossier nacrt 1220 --local`
(Hrđava špilja) composes with Nacrt uredio from its zapisnik, Ekipa deduped to
the two uncredited members, and both drawings clear of the taller block.
The drafter then raised **Istražili from 8 to 9 pt** in the Drive template;
the committed copy, the blank and `Cell.size` follow (nothing else moved).

**A printed design cut at the page edge is reported** (same day). That run
showed SB 1220's 10 m scale bar labelled "1": the plan PDF, printed 2026-09-24
at 22:10, predates the bar-under-the-plan fix committed at 22:27 (see
[3N scale bar](#3n-scale-bar-beside-or-under-the-plan-2026-09-24)) — its bar
still sat beside the plan, and the "0" lies past the paper. A dry run of the
current kit puts that bar under the plan. Compose cannot recover what the
paper clipped, so `cavedossier nacrt` now names any edge a printed design runs
past (`compose.cut_edges`, 0.5 pt tolerance) and says to redo KORAK 3. Of the
Drive's KORAK 3 prints only that plan is flagged.

## 3N file suffixes renamed (2026-10-04)

The user found `_pp` and `_lt` uninformative: an operator could not tell from
the name what had happened to a file. The 3N chain is now:

| Step | Before | Now |
|---|---|---|
| KORAK 1 (preprocessing) | `x_pp.csx` | `x_prep.csx` |
| KORAK 2 (postprocessing) | `x_pp_lt.csx` | `x_postp.csx` |
| KORAK 3a | `x_pp_lt_fin.csx` | `x_postp_resolved.csx` |
| KORAK 9 | `x_recovered_pp.csx` | `x_recovered_prep.csx` |

- **KORAK 2 replaces a trailing `_prep`; it does not append.** The operator
  saves the imported file under its own name (`x_prep`), so appending would
  give `x_prep_postp`. `sb_select.postp_base` strips a trailing `_prep`/`_pp`
  first. A save under some other name still gets `_postp` appended:
  `x_rad.csz` → `x_rad_postp.csz`.
- **`_resolved` is appended to the end**, as `_fin` was (user's wording: "so it
  stacks at the end"). The `.layout.json` sidecar follows the survey's name, and
  4S/4O find it and `_dimenzije.json` by glob, so they needed no change.
- **The old names stay readable.** The Drive already holds `_pp`/`_lt`/`_lt_fin`
  files (e.g. SB 1328's `051_819-1p_pp.csx`, made that same morning), and
  renaming them by hand is exactly the cleanup ritual the Drive rules forbid.
  Every reader takes both: the kit tools through
  `sb_select.PREP_ALL`/`POSTP_ALL`/`RESOLVED_ALL`, the dashboard through
  `state._SURVEY_SUFFIXES`, and the headless `.ps1` through its own copy of
  the list. Tools only *write* the new names.
- The dashboard's internal file kinds are renamed to match (`prep`, `postp`,
  `resolved`), so no stale `pp`/`lt`/`fin` keys are left in the code.
- Older entries in this record, the project logs and the session journal keep
  the old suffixes. They describe what was true at the time.

## 3N KORAK 3a: the layout menu drawn as sheets (2026-10-04)

The dashboard's 3a card offered only an empty "Raspored br." field, and the
proposals could be seen only by running the step and reading the console's
character sketch. The user asked for the arrangement to be shown on the card
right away.

- **The menu comes from the finisher itself.** `nacrt_finish.py
  --layouts-json PATH` runs the whole step as a dry run and writes the menu as
  data: the A4 page, the title block, each proposal's plan and profile
  placements (mm) and scales, and each design's wall outline in metres, in the
  padded-bbox frame its placement uses. The dashboard runs it as a script
  (`gui/layouts.py`), not by importing the layout chooser. The bboxes the
  chooser sees exist only after 3a has added the scale bar and the north
  arrow, so re-deriving them in the dashboard would drift. It takes 0.3 s on
  SB 1328 and is cached per (path, mtime, size).
- **Walls only, thinned.** The outline is the Borders layer (every item when
  a design has none), split into strokes at cPoints' `B` begin-sequence flag,
  and capped at 800 points per design. That is enough for a 176 px thumbnail,
  and a long cave's dense TopoDroid walls stay small. Smaller y is up in a
  cSurvey design, as in SVG, so nothing is flipped.
- **A click writes `--layout N`, and every newly loaded menu preselects 1.**
  The highlighted sheet and the command always agree, and a run from the card
  never stops at the console prompt. `--layout 1` is the proposal, the same
  as `--yes`.
- **Only the cave's own `_postp` files** are accepted by `/api/layouts` (the
  same candidate list the card's file menu shows).

Validated on the live SB 1328 `051_819-1p_postp.csx` in Edge (Playwright),
light and dark: three sheets (1:100 vertical, 1:100/1:200 and 1:200/1:100
side by side) match the console menu, and clicking sheet 3 put
`--layout 3` into the command.

**One scale for both designs is always on offer** (user, 2026-12-01). On
`cer-1p` the menu held only 1:400/1:500 and 1:500/1:400. The chooser drops a
candidate that another one beats on one scale without losing on the other
(`_dominated`), and that removed 1:500 for both. When neither the proposal nor
the alternatives have equal scales, the best equal-scale layout now comes
right after the proposal. If the menu is full it takes the last alternative's
place. The proposal itself is unchanged.

## 4O OSZ provjera: the obligatory fields, before 3N (2026-10-04)

**Problem (user).** 3N KORAK 3c warned that *Nacrt uredio* was missing — it
reads the title block from the zapisnik — when that could have been known, and
typed into the OSZ, long before the survey was finished.

- **A read-only check in 4O, `cavedossier osz provjera <broj>`**
  (`osz/provjera.py`), over the same zapisnik KORAK 4 picks in the intake leaf.
  It never writes anything.
- **Two groups, the 3N one first.** *Prije 3N*: the five cells the sastavnica
  takes from the OSZ with no real other source (Nacrt uredio, Crtali, Mjerili,
  Članovi ekipe, Datum). Crtali and Datum do have an SB fallback in 4S, but SB's
  author cell holds the *source* for a queued cave, so the zapisnik is where
  they belong. Istražile udruge is not in this group because 4S has a default
  society; it is CroSpeleo-obligatory. *Obvezno za katastar*: the OSZ-sourced
  rules of `dossier/gating.py`, mirrored by hand (5D stays the authority; 5D
  reads a dossier, this reads one docx, so the two are not merged).
- **The survey's cells are deferred, never missing.** KORAK 4 writes Duljina,
  Horizontalna duljina, Dubina, Visinska razlika and Širina / Visina-duljina
  ulaza from `<ime>_dimenzije.json`, so asking for them by hand would invite a
  number the measurement then overrides. They are listed apart as
  "3N upisuje".
- **Checkbox groups count by any tick**, matched diacritic-insensitively;
  Perspektiva is satisfied by its text *or* a tick. Placeholder text (`?`,
  `/`, `-`, `nema`, …, `core.people.is_placeholder`) counts as empty, the same
  way the sastavnica would print `?`.
- **Dashboard: on the existing step, not a new one.** The list rides on
  **OSZ popunjen (Word)** (`Step.warnings`). A gap 3N needs keeps that step
  `todo`, which makes it SADA before the 3N steps, and KORAK 3c repeats it. If
  only katastar fields are missing, the step stays done and still shows the list.
  The nacrt that was already composed with a `?` says so too, and filling the OSZ
  makes 3c stale through the mtime rule already in place.

Validated over the 48 zapisnici in the live intake tree. All 46 v10 documents
read. Nacrt uredio was empty in 41 of them, and five were complete for 3N. The
caves with all five 3N cells empty were untouched prefills. SB 1220 lacks only
Podrijetlo imena. The two legacy documents (1443, 1453) get the "run `osz
prefill` to migrate" message.


## Registar udruga: CroSpeleo is the ground truth (2026-10-04)

**Problem (user).** SB 1328's Istražili did not fit the Sastavnica: the OSZ's
`SKOL, SO Sv. Jakov Bitelić` was printed as written. The 2026-09-20 rule only
shortened a list when two or more entries matched the `SO/SD/SK/SU + named
entity` pattern; `SKOL` is already short and is not that shape, so the count
was one and nothing was shortened. Short forms should come from a registry of
society aliases, not from a pattern.

- **The registry lives in 0P (`core/societies.py`)**, not in 4S. Society names
  appear in the OSZ, the Nacrt, SB and izjave, so one stage owning it would
  make that stage a hidden dependency of the others. Its two JSON files are
  package assets and ship with the code to prod.
- **CroSpeleo is the ground truth (user).** Which societies exist, and their
  canonical names, come from CroSpeleo: `crospeleo_organizations.json`,
  generated by `cavedossier societies build` from a CroSpeleo objects export.
  The four organisation columns name every organisation CroSpeleo has
  credited (226 in the March 2026 export). crospeleo-automation's own
  organisation mirror is a Playwright scrape, gitignored and not on this
  machine, and the export makes it unnecessary. It splits comma-joined lists
  without a mirror: a seat has no quotes, no organisation word and at most
  three words, and a lowercase part continues the previous one.
- **A curated overlay on top, joined on the canonical** (`societies.json`):
  the working name, the `short` form, and aliases. It was seeded from
  crospeleo's curated registry and the HPS plaque list (the only complete
  society list in that repo), and every canonical was re-checked against the
  export. A curated canonical CroSpeleo does not know fails a test. Six
  HPS-listed societies CroSpeleo has never credited stay in the overlay
  without a canonical; `societies check` lists them. HPS "Speleo 8"
  (Karlovac, 080) is CroSpeleo's "Osmica" društvo, one entry (user); `SK
  Had`'s short form is `SKH`, as cavers write it (user).
- **Aliases include wrong spellings documents really carry.** The Bitelić
  society is a Speleo *sekcija* (CroSpeleo: `Speleološka sekcija PD "Sv.
  Jakov", Gornji Bitelić`), so its short form is `SS Sv. JB` (user). The
  OSZ's `SO Sv. Jakov Bitelić` is an alias, so 1328 resolves, and the
  Sastavnica prints the correct name instead of repeating the OSZ's.
- **Short forms are not invented.** A `short` is a known acronym (SKOL, SUE)
  or the rule's `<prefix><initial>` when it is unambiguous. Where the rule
  collides (SOK = Kozjak, so Kamenar is `SO Kamenar`; SOM = Mosor), the
  short form is the compact name. CroSpeleo organisations without an overlay
  entry get a rule short form only when no other society claims it.
- **Exact lookup, never fuzzy.** The key folds diacritics, case and
  punctuation, so `Speleološka udruga "Estavela", Kastav` and `speleoloska
  udruga estavela kastav` are the same key; any form is also accepted with
  the seat appended. Curated keys win over derived ones (`SO X`,
  `Speleološki odsjek X`), and a derived key that two societies share
  resolves to neither. A wrong society on a printed nacrt is worse than an
  unshortened one.
- **Istražili: the first rendering that fits at the authored size.** The
  candidates, in order: as written → each society's working name (only where
  it is shorter) → each society's short form; an unlisted society gets the
  pattern rule. The criterion is fitting at 9 pt, not merely fitting.
  Measured: `SU Estavela, SO Velebit` fits only at 7 pt, which the
  2026-09-20 decision already judged too small, so lists still shorten, while
  a lone `SU Estavela` stays as written. A lone canonical too long for 9 pt
  now becomes its working name (`SU Estavela`), not its acronym. Without a
  font to measure with, the 2026-09-20 rule still applies.

- **Searchable in the dashboard, beside Osobe (user).** The *Udruge* page
  (`/api/societies`) tabulates the registry and filters on a folded key of
  every spelling, so whatever form a document carries finds its society. It
  is a sidebar item, not a stage: the data belongs to 0P. It is read-only, and
  `societies.json` stays the place to edit.

Validated on SB 1328 live (`sastavnica 1328 --offline --local`): Istražili
`SKOL, SS Sv. JB` at 9 pt, with no overflow note. The four 2026-09-20 test
cases are unchanged.

## 3N KORAK 4 overwrites the OSZ in place (2026-10-04)

**User:** the backfill is not dangerous enough to need a `_stari_<datum>` copy every
time. It writes only the measured cells, and Google Drive keeps the file's versions.

- **Default: write into the same `SB_<broj>_OSZ.docx`.** The document is saved to
  `runs/osz/<broj>/` first and then copied over the original, so the file keeps its
  name and its Drive history, and the leaf collects no backups. A failed copy points
  at the run-dir copy and at Drive's version history.
- **`--keep-old` brings back the earlier behaviour.** The previous file is renamed to
  `_stari_<datum>.docx` and the new one takes its name. It is a checkbox on the
  dashboard's KORAK 4 card. The kit's `csurvey_4_upisi_osz.bat` runs the default.
- **`osz prefill` is unchanged.** It still keeps the `_stari` copy, because it
  rebuilds the whole document from the template and migrates the old content into
  it. That is a much bigger change than seven cells.
- The sidecar's mtime-before/after pair is recorded in both modes, so a KORAK 4
  write still does not make 3c stale.

## 4F: the processed photo replaces the original (2026-10-04)

**User:** like KORAK 4, `photos process` should overwrite by default, with copies as
an option. This reverses the 2026-09-01 rule "copies, never in-place edits". That
rule was there to keep re-runs with other targets free while the output size was
unsettled.

- **Default: the original is deleted once ITS copy is written in this run.** The
  leaf then holds only `SB_<broj>_…_<n>.jpg`. On the Drive mount a delete goes to
  Drive's trash, which keeps the file for 30 days, and the run's summary says so.
- **A skipped copy (`exists`) never costs its original.** Copy indices follow the
  sorted originals, so after a photo is added an existing `_1.jpg` may belong to
  another source. The run says how many originals stayed for this reason, and
  `--overwrite` re-cuts them and then replaces them.
- **`--keep-originals`** (a dashboard checkbox) is the old copies-only behaviour.
- The dashboard's *Fotografije ulaza* step is unaffected: processed files present
  means done, with or without the originals.

## 4F: a processed photo is never bigger than its original (2026-10-04)

**Found on SB 1328:** WhatsApp's 2000 × 1500 photos were cut to 1920 px and
re-encoded at quality 92, and every one grew by about 60 % (0.53 → 0.84 MB). That
was harmless while the originals stayed. Now that the result replaces the original,
it is a loss in both size and quality.

- **`LONG_EDGE_TOLERANCE = 1.10`.** A JPEG within the size budget whose long edge is
  at most 10 % over the target is kept byte for byte. A 4 % downscale is invisible,
  and the re-encode is not free. A 2400 px or 4128 px camera photo is still resized.
- **A JPEG source's own size is a ceiling on the quality ladder.** The resize steps
  down until the file is no bigger than the source. If no rung gets there, the
  highest quality within the budget is kept: not growing is a preference, the budget
  is the rule.
- **A >179 MP image is now an `error` line, not a crash.** Pillow's
  `DecompressionBombError` is not an `OSError`, and a live sweep of the intake tree
  hit one. Like every failed file, it keeps its original.

Validated without writing to the leaf (outputs went to a scratch folder): SB 1328's
five photos now come out byte-identical, and real camera photos in the intake tree
shrink as before (4128 px 3.14 MB → 1920 px 0.63 MB).

## 3N symbol themes: applied after import, keyed by TopoDroid name (2026-10-07)

Record: [project 0007](../stages/3N-nacrt/projects/0007-symbol-themes/brief.md).

- **Post-import (KORAK 2 onwards), not the cSurvey install folder.** Glyphs are spliced into each csx's
  sign pool, and lines and areas get library pens and brushes (`type="98"`). Nothing is installed into
  `C:\csurvey64`, so a theme survives cSurvey upgrades and is chosen per cave.
- **Keys are the TopoDroid name first, the cSurvey target second.** cSurvey's import drops the names. They are
  recovered by matching coordinates against the pre-import file, which needs KORAK 1's output or the raw
  export beside the `_lt`. This lets subtypes (`slope:steep`, `abyss-entrance`, `rope`) and symbols with no
  cSurvey sign look different.
- **One colour per symbol, plus white.** cSurvey paints every non-white fill in the item colour and ignores
  the SVG's colours. Themes therefore set colour per piece.
- **B/W is its own design** (`crno-bijelo` extends `boja`). Per piece it is recolour, a different render
  (pattern hatch, dash, outline mode for solid shapes only), or new artwork; water becomes 45° lines.
- **Artwork conventions:**
  - one Illustrator file; layers `Znakovi`/`Linije`/`Površine`; one named group per piece;
  - fills only;
  - line units are the repeating piece, with no baseline and no padding shapes;
  - area tiles are small scatter clusters;
  - arrows are drawn pointing up.
- **The rest is numbers in `theme.json`:** dashes, spacing, density, size, alignment.
- **Labels stay labels** (`danger`, `plus`, `minus`, `plus-minus`, `anchor` `f`), so they are readable
  without a theme. The theme step converts them to glyphs (T9, built 2026-10-07): a label whose recovered
  TopoDroid name has a theme glyph becomes a sign item (type 6, no `sign=`, as cSurvey imports an unknown
  point); `anchor` stays the label `f`; undo restores the label byte for byte. Checked on the mockup run
  through KORAK 1: labels with no theme, club glyphs in both themes.
- **The theme is chosen per cave on Mapiranje simbola (T4, 2026-10-07).** It is the top-level `"theme"` of
  the cave's `tdx-mapping-objekt.json` (`tdx_mapping.diff/merge` carry it; `null` = none). The shared default
  sets none, so a cave without a choice keeps cSurvey's look. The page previews the theme from its own SVGs
  (a sketch, not cSurvey's rendering); line sides come from `theme_apply.side_for`, so page and print agree.
  The theme step that reads it is T5.
- **Boja is the shared default, picked in KORAK 2 (user, 2026-10-22).** `tdx-mapping.json` now sets
  `"theme": "boja"`, so a cave without a choice gets the colour theme; "bez teme" in a cave writes
  `"theme": null`. The picker moved off Mapiranje simbola into the 3N page's KORAK 2 card, where the theme is
  applied ("put theme selection … at the step when it is being decided for survey, and let this subtab be just
  for custom selection of symbols"). It saves at once, only the theme, from the saved mapping. Mapiranje keeps
  the theme's previews and links back.
- **The theme step is KORAK 2's last step, inside `fix_imported_linetypes.py` (T5, 2026-10-07)**, not a
  separate launcher. So the double-click, the drag-and-drop and a dashboard KORAK 2 all theme the `_postp`
  the operator then draws in, with no new step to learn. The pre-import file for name recovery is found beside
  the survey (`_prep` first, else the raw export). Fail-soft: a problem is a warning and the `_postp` stays
  unthemed. Items drawn afterwards in cSurvey keep cSurvey's look. Validated on the real bunker_studena pair
  (22 signs, 9 lines, 2 areas themed; headless print OK) and from the staged kit.
- **Tuning rounds r9–r11 (2026-10-07):** `crop: none` merges a tile into one even-odd path, so a shape
  drawn inside another cancels to a ring (blocks → default crop); the split closes filled open polylines.
  cSurvey also outlines every tile shape with the brush pen. On the print that is one device pixel (0.375 pt),
  already the thinnest possible; `BrushLinesScaleFactor` (read only from each view's `<options>`) cannot go
  below it (r12, 2026-10-07), so no theme field was added. Thin artwork such as ice is thinned in the drawing.

## Dashboard help: a "?" on every part of the page (2026-10-08)

The user asked for a **?** on each segment of the Speleo nadzorna ploča, so that someone who has never
seen the software understands what the step does and what to do next.

- **A click, not a hover.** The popover opens on click and stays until a click elsewhere or Esc, so it
  can be read without holding the mouse still and works on touch. It replaces the one earlier hover
  balloon (the Osobe · izjave legend).
- **Short and guiding.** Each text is a title, one or two sentences on what the part is, at most four
  "what to do" lines, and one closing hint. No internals: no file formats beyond what the operator sees,
  no code names. Croatian, en dash only.
- **Granularity:** the top bar (SB badge, Objekt, Ispis), every page head (Pregled, Brze radnje, each
  stage, Mapiranje, Udruge), every Pregled card, every ★ recipe, the dosje cards and the Mapiranje
  sections. Not on each command card: those already show their own help line, and a stage's **?** ends
  with one shared line on how a command card works (Pokreni, "piše", Kopiraj).
- **One file, checked.** All texts live in `gui/static/help.js`; a test fails when a `?` has no text, or
  a stage or recipe in `catalog.py` has none, so a new tab cannot ship without its explanation.
- **Survives a reload.** A cave or job finishing in the background re-renders the page; the open popover
  follows its **?** onto the new page instead of vanishing. Checked in the running dashboard (Chromium,
  cave 651: Pregled, 3N, Brze radnje, 5D, Ispis).

## 3N entrance dimensions: a drawn pit rim beats the splays (2026-10-22)

Extends [the 2026-10-02 rules](#3n-entrance-dimensions-splays-first-walls-as-fallback-2026-10-02).
SB 968 (Češki turist) came out of KORAK 3a with no entrance size. The survey starts at the pit's
bottom, and its rim station 4 has only two flat splays (13.3 and 14.0 m, 95° apart). That was
under the three-splay minimum, and the walls fallback missed too, because the station stands 2 m
outside the drawing. The opening itself is drawn as three TopoDroid `abyss-entrance` strokes. The
rim gives 7.0 × 14.3 m, and the two splays with the station would give 9.3 × 20.1 m. The user:
"the rim one is correct and should be considered".

- **The pit reading takes the drawn rim first**, then the splays, then the wall footprint. The
  rim is the strokes that chain into one opening (ends within 2 m), the one nearest the entrance
  station if within 5 m. Its min/max extent gives Širina × Visina/duljina, as before.
- **A drawn rim at the entrance makes the geometric guess a pit.** It still only matters when the
  zapisnik's *Vrsta objekta* says nothing.
- **Two splays are enough for the splay fallback**: with the station they span an opening.
- **Rim and splays more than 25 % apart is a warning** (`uzet rub; provjeri crtez ili splayeve`):
  either the sketch is undersized or the splays overshot the rim.
- **KORAK 2 names its hidden ring copies `rub ulaza u jamu (KORAK 2)`.** KORAK 3a reads a `_postp`
  that cSurvey has saved, which keeps no TopoDroid names. KORAK 2's hidden cave-area copies of the
  rings keep their name through the save. Copies from an earlier KORAK 2 are all named
  `obris spilje (KORAK 2)`. They count as rings when they are one sequence and ≥ 80 % of their
  points lie on visible lines. An exact match fails on SB 968, whose rims were merged and trimmed
  later. The walls outline is built from area borders in several sequences.

Validated on every `_postp` on the Drive (4). SB 968 → rim 7.0 × 14.3 m. lidar_158 (SB 1465,
archived) → rim 4.0 × 7.8 m, in line with its walls (3.7 × 6.9 m); it was 6.7 × 20.4 m from the
splays, and the geometry had guessed horizontal. The other two have no rim and are unchanged.
A fresh KORAK 2 of SB 968 writes the new name and measures the same.

## 6P predaja: the archivist's last gate, one click (2026-10-22)

**The spec (user, 2026-10-22).** Someone else does everything upstream. The
last step is viewed by the society's archivist, so it carries **all the material
to check once more**: the Nacrt, the OSZ, the photos. If the archivist is
satisfied, **one click**:

- fills the Nacrt PDF and the OSZ with the Katastarski broj;
- reflects the change in SB;
- moves the files on the Drive.

Built as `cavedossier deliver` + the dashboard's 6P page
([README](../stages/6P-predaja/README.md),
[design](../stages/6P-predaja/docs/m6-delivery-design.md)).

What was settled building it, and why:

- **The review is a page, the confirmation is the click.** No stored "reviewed"
  state: it would be shared state that rots, and the plan recomputes in ~3 s.
  The tick box plus a dialog that is always shown (even with "ne pitaj više")
  is the archivist's signature.
- **`--apply` requires `--katastarski-broj`.** The click carries the number the
  archivist saw. If SB moved on in between, the run refuses instead of
  delivering under an unseen number.
- **The guard re-reads SB inside the Excel session.** The row is found again by
  Redni broj, and the number must still be free and still `max + 1`. Napomena,
  Fotografija ulaza, Duljina and Dubina must still hold what the review showed.
  A refusal closes the workbook unsaved.
- **Documents are staged before SB is written** (a change from the 2026-09-02
  order). Every cheap failure — a locked OSZ, a PDF whose cell cannot be found —
  now happens before the number is reserved.
- **The Nacrt is edited, not recomposed.** The archivist approved this PDF; a
  recompose could pull in a later OSZ edit. The `0000` span is redacted
  (middle half only, so the label survives) and the number is set at its
  centre, baseline and size. This works on both routes.
  - An Illustrator PDF loses `/PieceInfo`, `/Thumb` and the XMP in the stamped
    copy (the 2026-09-19 trap).
  - The leaf keeps the editable unstamped original; only `!!Nacrti` gets the
    number.
- **The number is written as 3 digits** (`007`), as the archive does. Measured:
  `!!Nacrti/884…889.pdf` title blocks and `!!Osnovni zapisnici/886…889.docx`
  cells read the bare number.
- **`Link Nacrt`, `Link Zapisnik` and `Godina zadnjeg istraživanja` are never
  written.** On the live SB they are table formulas over the number
  (`HYPERLINK(".\!!Nacrti\"&B…)`, `RIGHT(O…,4)`). The 2026-09-02 design had
  planned to write the links. The row writer now refuses any formula cell.
- **Napomena: the queue flag becomes `ok`.** The 2026-09-02 design said only
  "clear the flag". The live SB shows what numbered rows say instead: 768 of
  901 are `ok`, and most others are `ok, <note>`. So:
  - `za istražit, [n,] <note>` → `ok, <note>`;
  - empty → `ok`;
  - anything else stays, with a warning.
- **SB still wins.** Duljina and Dubina are filled from the zapisnik only when
  empty; a disagreement is a warning. A gate-1 *Missing 'Dubina'* that the
  delivery itself fills is lifted. Found on SB 968, whose OSZ said 13 m.
- **The checkbox-group manifest stopped being a prerequisite.** `osz provjera`
  (2026-10-04) already answers "is Vrsta objekta ticked" per group, with SUE
  marked, so delivery asks it.
- **The five 2026-09-02 open questions** were taken as that note proposed:
  - the photo index stays;
  - the Nacrt is `<broj>.pdf` only (with several, the newest goes, plus a
    warning);
  - the leaf goes to `Arhiva/<broj>_<Ime>/`;
  - dev-only first;
  - the SB write is the number + Napomena + Fotografija ulaza + empty
    Duljina/Dubina.

  All revisitable.
- **Resume, not rollback.** A failure after the SB write leaves the number
  reserved. A re-run plans a *resume* under it and skips what the manifest's
  `done_dst` says is filed. `--rollback` stays in the backlog until a real
  failure shows which half breaks.

**Validated** on 2026-10-22:

- 22 unit tests;
- a live dry run (SB 968 → 902, blocked by one missing izjava);
- the stamp on SB 968's real Nacrt and OSZ, checked visually and opened in Word;
- the [rehearsal protocol](../stages/6P-predaja/docs/sb-write-back-design.md)
  on a **copy** of the sandbox with real Excel:
  - formulas, the 3 data validations and all 18 VBA modules survived;
  - a second run was refused;
- a full `--apply` on a scratch Drive tree with real Excel.

**Nothing was written to the live SB or moved on the live Drive.** The first
live delivery is the archivist's.

## The SUE gate moves to 6P; 5D judges CroSpeleo only; izjave are CroSpeleo's (2026-10-22)

**The correction (user, 2026-10-22).** "Izjava is not a gate for SUE katastar,
but for CroSpeleo it is. Refactor 5D so that it deals with gating for CroSpeleo
only, while keeping 6P for SUE katastar." It amends
[the two-gate workflow](#the-workflow-this-encodes-two-gates) of 2026-08-26,
which had put *izjave* among the things that earn the katastarski broj.

What changed:

- **5D has one gate: CroSpeleo.** `GateLevel` and the per-rule `level` are
  gone. `ReadinessReport` carries one verdict (`ready`, `blockers`, `warnings`,
  `unchecked`), and `report` prints it. `report --gate` is removed (the exit
  code is CroSpeleo's), and `to_view` has `gate` instead of `gates`.
  - The rule table is unchanged in substance: it is the full Protokol v6 bar,
    including the per-author izjava **blocker** and the per-person warnings.
  - CroSpeleo needs the SUE number, so 5D comes **after** delivery. The
    dashboard's workflow lists *Izjave* and *Dosje – prag CroSpeleo* after
    *Predaja*.
- **6P owns the SUE gate.** `predaja/gate.py` holds the old gate-1 SB rules
  **without the izjava**:
  - Ime objekta, Lokalitet, Najbliže mjesto, Razdoblje istraživanja, Autori
    nacrta ili izvor;
  - a Dubina in SB **or** the zapisnik (delivery fills SB from it);
  - §5.1 coordinates + pločica (blockers from 2015, warnings before; a kaverna
    needs no pločica, read from SB or the zapisnik's ticks).

  The rest of the SUE gate is the leaf checks 6P already had: `osz provjera`'s
  SUE fields, the Nacrt, a processed photo.
- **On the 6P page the CroSpeleo verdict is information, not a blocker**: one
  note — "CroSpeleo (5D, idući prag, ne priječi predaju)" — and the people card
  still shows who lacks an izjava, so the archivist can chase it for the next
  step.
- **Why not keep the SUE rules as a 5D level that 6P reads?** Because the user
  asked for one owner per gate, and a level flag inside one rule table is how
  the izjava ended up in the wrong gate: nothing showed which requirement
  belonged to whom. 6P's rules are short, explicit and live beside the action
  they guard. 5D's table is the CroSpeleo manifest and nothing else.

**Validated.**

- The test suites of 5D, 5O, 0P and 6P are rewritten to the one-gate model,
  with three new 6P tests. One of them asserts that a cave whose author has no
  izjava passes the SUE gate.
- Live: `deliver 968` went from blocked (*Missing 'Izjava za katastar' for
  F.Karabaić*) to **ready, 902**, with "CroSpeleo: 3 blokera" as the note.
- Live: `report --broj 968` prints the single CroSpeleo verdict.

## The dashboard on the Drive: one launcher, every .bat retired (2026-10-22)

The user asked to publish the dashboard to the Drive's `SurveyScraper5` folder
so others can use it, and to retire the many `.bat` files there. They also
asked whether it should be a priming script followed by opening an HTML file.
Settled the same session:

- **Not a static HTML file.** That was settled on 2026-09-24
  ([The dashboard](#the-dashboard--cavedossier-gui-2026-09-24)): the page runs
  tools and opens files through its server, and every API call carries a
  token baked into the served page. A file opened from the Drive would be a
  dead page. The answer is **one launcher that primes and then serves**: the
  existing bootstrap installs or updates, then starts `cavedossier gui`
  and opens the browser on it.
- **One launcher, `SurveyScraper5.bat`, with no version in its name.** A desktop
  shortcut to it survives every release. The version it starts is baked
  into it (`v<X>\bootstrap.ps1`) and logged in `VERZIJE.txt`.
- **Every `.bat` retired (user).** The five `cavedossier_*_v1.10.bat` launchers and
  the whole `csurvey_*` kit (KORAK 0–4, 9, its guide and `csurvey_alati/`)
  move to `_arhiva/` on the first publish. The dashboard already ran KORAK
  1–4 and every `cavedossier_*` command. **KORAK 0** (cSurvey app settings
  plus the local cSurvey copy) now runs once per install inside the
  launcher's first-run setup, fail-soft. **KORAK 9** (zip rescue) and both
  KORAK 0 halves are dashboard buttons on the 3N page (`3n-k9`,
  `3n-k0-settings`, `3n-k0-local`). A zip in a cave's folder is now its own
  file kind (`zip`). `build_csx_kit.py --publish` refuses; `--publish-to DIR`
  still makes a private drag-and-drop copy.
- **The 3N tools ship inside the bundle** as `csx-alati/` (the kit's
  `TOOLS` list plus `inspect_survey.py`, and the themes as `teme/`), so the
  dashboard no longer depends on a Drive folder. `gui/state.py tools_dir()`
  finds them at `<workspace>/csx-alati`. The tools found the shared cSurvey by
  their own position on the Drive. From `%LOCALAPPDATA%` they now fall back to
  `LOCAL_DRIVE_ROOT/!!!Digitalizacija/Software/csurvey64`
  (`csurvey_driver.drive_csurvey_dir()`). That is also why KORAK 0 runs
  after the `.env` is written.
- **Hidden, and it stops itself (user).** The server starts with no window
  (`Start-Process -WindowStyle Hidden`, output to
  `logs\gui_v<X>_<stamp>.log`). It stops **10 minutes after the last page
  went quiet** (`--idle-minutes 10`). The page pings every minute, and any
  API call counts. It never stops while a job is running. The page's
  **Zatvori** button is `POST /api/shutdown`, which asks first when a job is
  running. When the server is gone, the page shows a banner saying to
  double-click the launcher again. Rejected: a visible console window
  (closed by accident too easily).
- **Reuse, never a second server.** `cavedossier gui --state-file` writes
  `%LOCALAPPDATA%\CaveDossier\gui.json` (`url, port, pid, token, root,
  started`) and removes it on exit, but only if it is still its own. The
  launcher pings that server. If it is this version's (`root` = the install
  dir), the launcher only opens the browser. If it is an older version's,
  the launcher asks it to stop. A 409 (a job running) leaves it alone and
  opens it instead. A new server is recognised by `started`, not by pid:
  `cavedossier.exe` and the venv's `python.exe` both hand over to a child
  process.
- **6P is visible to everyone (user).** The prod dashboard is the dev one.
  `deliver --apply` keeps its confirm dialog, and SB is protected by the
  Excel-COM guard and backup. The suggested `ARHIVAR=1` gate was declined. So
  the prod install now adds the `[sb-write]` extra (xlwings), without which
  the apply button could not write SB.

Validated: 1040 tests green, 11 of them new (watchdog idle/job/stop,
ping/shutdown over HTTP, state-file ownership, the bundle carries every tool
the catalog names, the retirement sweep, the bootstrap's start/reuse/KORAK 0
shape). The generated `bootstrap.ps1` passes PowerShell's parser. The
dashboard section of the generated bootstrap was run live against the dev
venv from a `cmd` window that then exited:
- a hidden server came up on 8766 and outlived the console;
- a second run reused it;
- with a 1-minute idle setting, it stopped itself 70 s after the last ping and
  removed its state file;
- a run with a different install root asked it to stop, and it did.

The full first-run install (pip, Chromium, geodata, KORAK 0) was not run here.
It is the first `/publish` of v2.0.

## 6P fills Z, Zagađenost and Ledenica from the OSZ (2026-10-23)

902 Češki turist was delivered with SB's `Z`, `Zagađenost` and `Ledenica`
empty. Its OSZ had the kota (696, DMV), the *onečišćenje otpadom* box ticked
and no snow or ice boxes ticked (user). Delivery had filled only Duljina and
Dubina. It now fills all five from the zapisnik through
`predaja/plan.osz_fills`, under the same rule:

- **SB wins.** A cell is filled only when it is empty. A disagreement is a
  warning and SB keeps its value.
- **Z ← Kota ulaza.** The OSZ gives the kota in whole metres, so a gap
  under 1 m (SB 695.6 vs OSZ 696) is rounding, not a conflict.
- **Zagađenost:** `DA` when any box in the zapisnik's Zagađenost group is
  ticked (*onečišćenje otpadom*, *minsko-eksplozivna sredstva*), otherwise
  `NE`. With nothing ticked and a narrative that still describes pollution
  (not empty, not a placeholder like `/` or `nema`), the cell is left empty
  and a warning asks for DA/NE by hand. A NE that contradicts the text would
  be worse than an empty cell.
- **Ledenica:** `DA` when *prisutnost snijega* or *prisutnost leda*
  (Mikroklima) or *led* (Opasnosti) is ticked, otherwise `NE`. The entrance's
  *zatrpan otpadom* closure does not count as Zagađenost.
- SB's values are only `DA`, `NE` or empty (live SB, 2026-10-23: 117 / 997
  Zagađenost, 73 / 1041 Ledenica).

Validated against every readable v10 OSZ in `!!Osnovni zapisnici` (886–901,
16 caves). All 16 match SB on all five cells, with one exception. On 897,
SB has Zagađenost `DA` while the OSZ ticks nothing and its narrative reads
*Nema*. That is a real SB/OSZ disagreement, and delivery would report it as
a warning. On 902 the rule yields exactly Z 696, Zagađenost DA, Ledenica NE.

## Gost: 3N for a survey that is not in SB (2026-11-25)

The user asked for a demo route: take any survey, for example one a caver from
another club brings, type its data by hand without linking it to SB, and run 3N
as normal. Settled:

- **A separate page on the same dashboard, not a second app.** It is `/gost`,
  linked from the top bar and opened directly by `cavedossier gui --gost`. The
  main page is keyed by a Redni broj everywhere: the cave picker reads SB, and
  the files come from the `SB_<broj>_…` Drive leaf. A "mode" of that page would
  have touched every view. A page of its own reuses the server, the jobs, the
  stylesheet and the catalog's 3N actions, and leaves the archive page alone.
- **A guest project is a local folder** under `%LOCALAPPDATA%\CaveDossier\gost`.
  That is outside the versioned prod workspace, so a bundle upgrade never takes
  it along. It holds the survey files and `podaci.json`. There is no delivery:
  the folder is the destination. Nothing touches SB, the Drive or an OSZ, which
  is why the page's runs need no confirmation.
- **Only KORAK 3c needed new code.** KORAK 1–3b already take a file path and
  never read SB. `cavedossier gost nacrt` is the SB-free twin of `nacrt`. It
  uses the same template, renderer, formatters and composer, so a guest sheet
  looks like an archive one.
- **Precedence per cell: typed > measured > geo > stub.** The typed value is the
  guest's explicit answer, so it wins. The measured lengths, depth and Mjerilo
  fill what was left empty, which is the normal case. Lokacija and Nadmorska
  visina come from the typed HTRS through the 4G finders, fail-soft, because a
  guest's cave may lie outside the Croatian data. Katastarski broj can be typed
  here (the archive route keeps `0000`), because a guest's cave may already
  have its number.
- **Mapping, theme and layout sheets are the main page's own code, pointed at
  the project.** The user asked for these after the first version (the same
  day): per-symbol mapping, the theme, and a visual Raspored. The guest page
  loads `mapping.js` unchanged except for one hook, `window.MAP_TARGET`, which
  sends its calls to `gost-mapping?id=` instead of `mapping/<broj>`. Server
  side, `gui/mapping.py` gained `view_folder`/`save_folder`/`reset_folder`,
  which the archive's by-broj functions now call too. So there is one mapping
  editor, not two. The override is the project folder's
  `tdx-mapping-objekt.json`, which KORAK 1 and 2 already find beside the
  survey file, so the 3N scripts needed no change. The KORAK 3a sheets are
  `gui/layouts.py` on the project's `_postp`, drawn by a port of the main
  page's picker. Checked in headless Edge against the real `_pp_lt.csx` from
  SB 1220: the two sheets (1:200 proposal, 1:250) and the full symbol table
  with the theme's artwork rendered.
- **A clipped hatch is not ink (4S compose, every route).** The first real
  guest survey (Špilja Mot) was refused on every layout with exit 99. The
  profile measured 27.5 mm against a reserved 25.1 mm. The cause was cSurvey's
  water hatch: long lines clipped to the area outline, whose unclipped path
  boxes ran 6 mm past anything visible. `ink_bbox` now cuts each path to the
  clip paths it sits under (`_visible_extent`, PyMuPDF's extended drawings),
  which gives 21.4 mm, the same as the rasterised ink. `cut_edges` keeps the
  raw extent, because there the paper is the clip and a page-sized clip path
  must not hide a cut. The archive's nacrt and sastavnica share the
  composer, so they get the fix too.
- **The archive's logo comes off.** Another club's nacrt must not carry the
  Estavela mark. The redaction removes only the vector art fully inside the
  logo cell (`LOGO_BOX`), so the cell border survives. A `logo.png`/`logo.jpg`
  in the folder goes in its place.

Validated 2026-11-25 through the page's own API against real data. A raw
`.csx` from SB 1220 went through KORAK 1. SB 1220's postprocessed file then
went through 3a (a dry run, then `--yes`), 3b (real cSurvey, headless) and 3c.
The result was a 1:200 sheet with the measured 18 m, 16 m and -5 m, the typed
cells, and an empty logo cell.

## 3N cross-sections: beside the cut, with cSurvey's own marker (2026-11-29)

The user's sample `cer-1p (1).csx` has two TopoDroid cross-sections, `xx5` and
`xx7`. After a GUI import their section signs sat where TopoDroid put them, but
both section drawings lay on the plan origin, around station 1. The user asked
how to get each section near the place it was cut, and whether a separate cave
branch was the way to do it. Settled:

- **No branch.** In cSurvey a section's drawing is bound to its section sign
  (`cItemCrossSection`): every point is bound to the section's pseudo-segment,
  which sits on the sign (`cItemCrossSection.vb:996-1006`). Dragging the sign
  drags the drawing (`MoveBindedObjects`). A branch carries shot translations.
  It is the wrong tool for this and would only add a branch to the survey data.
- **The cause is cSurvey's import.** `cImportTopoDroidHelper.vb:366` converts
  the nested drawing with a `Location` of `SizeF(0, 0)`, and the real offset is
  commented out. Only a warp would carry the drawing onto its sign, and a GUI
  open never warps: `Load` runs `Calculate(False)`. The headless driver's
  `recalc` runs `Calculate(True)` and does carry it. That explains why only the
  GUI file showed the problem. Once cSurvey has saved the file, a recalc moves
  nothing more (checked).
- **The fix is in KORAK 2, never KORAK 1.** A raw file whose sections were
  already moved in KORAK 1 was shifted a second time by `Calculate(True)`
  (checked: double offset). KORAK 2 works on the settled, saved file.
  `xsections.py` runs first in `fix_imported_linetypes.py`. The postimport key
  is `xsections`, on by default.
- **Placement: beside the cut** (user's choice over "on TopoDroid's spot"). The
  drawing and its sign move together along TopoDroid's drawn cut line, past the
  end the sign sat at, until the drawing clears that end by `XS_GAP` (1 m). The
  sign is the section's station, so cSurvey's own splay border and reference
  cross stay right. If the drawing would then cover a wall, a shot, a splay or
  another placed section, it is pushed further (0.5 m steps, up to 20 m), and
  the cut's other end is tried too. The shorter push wins. `xx5` needed this:
  past its west end it lay on the side passage at station 13, and it now lies
  east of the passage. If neither end has room within 20 m, the drawing's
  centre is searched on rings around the cut's end (1 m apart, 24 directions,
  the cut's outward direction first, out to 200 m), and the first clear spot
  wins. Placed sections, and drawings already in place (an earlier run or
  moved by hand), count as solid boxes, so a section can neither overlap nor
  sit inside another. Added 2026-11-29 after `cer-1p.csx`: five sections about
  20 m tall, and `xx4` had fallen back onto `xx1`. If even the rings find
  nothing, the drawing still moves and KORAK 2 says to place it by hand.
- **Cut line: cSurvey's native plan marker** (user's choice over "keep the
  drawn line, restyled" and "leave it"). The drawn line imported as a dashed
  presumed wall called `xsection … -id <name>`. It is replaced by a
  `cItemPlanCrossSectionMarker` (type 29) on the sign's shot. The marker's
  values come from the drawn line:
  - `markerposition` is where the line crosses the shot, counted from the
    shot's `from` station.
  - `plandelta` is the line's angle against the perpendicular.
  - `left`/`right` are the distances from the shot to the walls along the
    line.

  The marker gets `planmarker=<index>` on the `<crosssection>`. It is appended
  last in the Signs layer, so no other index moves. Later steps only append
  there. The drawn line is deleted only after its marker exists, and only when
  no point join refers to its layer. Profile sections are placed the same way
  but keep their drawn line; a profile marker is backlogged.
- **Idempotent.** A drawing counts as misplaced only while its extent covers
  the origin and not its sign. A drawing moved by hand is left alone. A section
  that already has a plan marker gets no second one.
- **Wall merge leaves section strokes alone.** `wall_orient` (its merge, its
  orientation and the hidden cave area) now skips items bound to a section. The
  open outline strokes of a section would otherwise be merged into the cave
  border.

Validated 2026-11-29 with real cSurvey, headless:

- The user's GUI-saved file went through KORAK 2. It loaded and recalculated
  with nothing moving, both markers were re-saved by cSurvey as its own, and
  the plan was printed.
- A test variant put the cut on shot 0→1, which the calculation walks backwards
  from the origin, with walls 0.85 m and 3.04 m away. The marker sat at 40 %
  from station 0 and both ticks started at their walls. So cSurvey's `left` is
  the from→to bearing − 90 side for every shot, and no swap is needed.
- KORAK 3a and 3b ran on the result. 11 synthetic tests in
  `tests/test_xsections.py`.
- **The section's own sign (user, 2026-12-01).** The cross cSurvey draws on a
  section is no shot. It marks the section's station: the point where the
  survey line passes through the section plane, seen end-on
  (`cItemCrossSection` `oBasePoint`). It is 4 × 4 m by default, and its pen is
  hard-coded black (`cPaintObjects.vb:47`), so a file cannot colour it.
  KORAK 2 therefore sets `crosswidth`/`crossheight` to 0 and draws its own:
  - a 1 m cross in the centerline's red (`-65536`), as a line with an inline
    custom pen;
  - the shot's name (`6–7`), in red bold at `textsize` Large, so it is as
    large as the station numbers.

  Both are bound to the section like its sketch, so they move with it, and
  they are named `presjek:<id>` so a re-run adds nothing. The section name
  is Large too: `textsize` on the sign, and `textsizeenabled` + `textsize` on
  the plan marker. Checked on `cer-1p`: cSurvey loads, recalculates and
  re-saves all ten items unchanged, and prints them.

## 3N cSurvey start-up: NGen, from the dashboard (2026-12-01)

Every step that opens cSurvey waited about 20 s. The user asked for the
existing window to be reused instead.

- **Reusing a running cSurvey is impossible.** cSurvey is not single-instance
  (`IsSingleInstance = false`) and has no IPC. A `.csx` dropped on its map
  becomes an attachment, not an open. Faking keystrokes into it would break on
  unsaved changes, dialogs and focus.
- **The time is .NET JIT, so the fix is NGen.** Measured on the dev laptop:
  about 20 s to the window with or without a survey, and 17.8 s of CPU in
  18 s, with no network. After `ngen install cSurveyPC.exe` it took about
  10 s, with all 44 assemblies loading as native images. The rest is
  cSurvey's own start-up.
- **One optional button, not part of the automatic first-run setup.** It is
  dashboard 3N › *cSurvey na ovom računalu* › *Ubrzaj pokretanje cSurveya*
  (`csurvey_ngen.py install`). NGen needs admin rights. The tool asks through
  UAC (`ShellExecuteEx runas` of `cmd /c ngen … > log`), waits, and prints the
  log. ngen's "Failed to load dependency" lines are only counted. A UAC
  refusal is a message, not a crash.
- **Staleness:** a stamp of the compiled `cSurveyPC.exe` (size and mtime) sits
  beside it. `check`, which needs no admin, says not done, done, or stale
  (cSurvey replaced since). A stale image only costs speed: .NET rejects it
  and compiles on the fly.
- **Where it lives on the page (same day).** At the top of the 3N tab there
  is a folded panel, *cSurvey – instalacija i postavke*. It holds the three
  KORAK 0 buttons in setup order: copy, settings, speed-up. The panel used to
  be a group at the end of the page, called *cSurvey na ovom računalu*.
  - Its header chips come from `csurvey_status.py` through
    `/api/csurvey-status` (cached 30 s, asked again after every job). They show
    *instaliran* / *postavke* / *ubrzan*, or what is missing.
  - The panel opens by itself while something needs doing. Otherwise it keeps
    the state the user last chose (localStorage). A newly appearing problem
    opens it again unless the user folded it away while that problem was
    showing.
  - *Dijagnostika* became the same kind of folded panel, right below. Any
    stage's group named in `TOP_GROUPS` (app.js) is drawn this way.

## 4G locality map: a web map, Lokalitet by scale tier (2026-12-01)

The user asked for a map in the 4G tab: the entrance on a base map, the
closest RGI toponyms, which of them went into Lokalitet, and a way to tick or
untick them. The plan, its measurements and tasks T1–T11 are in the brief,
[4G project 0001](../stages/4G-geo/projects/0001-locality-map/brief.md).
T1–T4 were built the same day.

**A dynamic map, not a static image** (measured 2026-12-01):

- The finder's cold start costs the same either way: geopandas 1.4 s, the RGI
  gpkg 1.75 s, the boundaries 1 s.
- A static image would add matplotlib (2.1 s to import, 0.7 s to draw) plus a
  base map fetched by the server. It would also have to be redrawn on every
  tick.
- The DGU TK WMS answers in EPSG:3857 (a 256 px tile in 0.42 s), so Leaflet's
  stock WMS layer works without a custom CRS.

**Decisions** (user, 2026-12-01):

| # | Decision |
|---|---|
| D1 | Lokalitet precedence: **the operator's map choice > SB > RGI auto**. A choice that differs from SB is proposed in `dopune-sb.csv`; SB is never written |
| D2 | The choice is kept in `lokalitet-objekt.json` in the cave's `SB_` folder |
| D3 | Several names are written **from small to regional**, by distance within a tier |
| D4 | Najbliže mjesto is not pickable on the map (geo-admin wins it, 2026-09-01) |
| D5 | Base layer **DGU TK25** only, plus *Bez podloge* offline. No orthophoto, no OSM: DGU already sees the entrance through RGI and georef.hr |
| D6 | An unsuitable name (naselje, chapel, road) may be ticked, with a warning |
| D7 | `geo fetch-data` also fetches the DMV tiles under every SB cave (`--no-dem` skips) |
| D8 | The automatic Lokalitet appends a regional name **only when an extent backs it**: the island the cave is on, or a protected area containing it |
| D9 | SB's neighbouring caves suggest regional names on the map, with a count; never picked automatically |

**RGI has no extents, so scale comes from the type.**

- Every RGI name is one point. The WFS has one feature type, with geometry
  `gml:PointPropertyType` and no hierarchy field.
- Velebit, Ćićarija, Biokovo and Gorski kotar are one label point each. So
  distance ranks small features well and regional ones not at all.
- `geo/scale_tiers.py` reads the tier from `vrstaobiljezja`, matching the
  whole folded value (substrings collide: *gora* / *dio gore*, *polje* /
  *polje u kršu*). The tiers are mikro (shown within 2 km), lokalno
  (`dio planine`, `brdo`, `draga`…, within 5 km) and regionalno (`planina`,
  `gora`, `polje u kršu`, `otok`, parks…).
- **Named forests are mikro.** As lokalno they were 32 of SB 1220's 44 names
  within 5 km.

**The hillshade is made per cave, from the DMV, as black with alpha.**

- A window ±4 km around the entrance is mosaicked across tile seams and
  reprojected to EPSG:3857 at 8 m/px. Reading and shading a window takes
  about 11 ms.
- It is smoothed before shading (σ ≈ 28 m). The DMV's 20 m grid carries faint
  ~500 m block seams and triangle facets, visible in the raw grid itself, which
  a hillshade otherwise draws as a grid of lines.
- **One light from 315°.** A multidirectional shade was tried first; over
  TK25 it read washed out.
- The PNG is written by the standard library, so no Pillow is needed.

**DGU watermarks its WMS.** Every TK25 image, 256 px tiles included, carries a
faint repeated "GEOPORTAL". The capabilities list no fees and no access
constraints. It is accepted for now.

**The DMV is bigger than planned.** 1,475 SB caves with coordinates need **19
tiles, about 650 MB** (the plan guessed 6). Fetching them took 22 s here.

**The one-time geo download is a folded panel**, the same kind as 3N's cSurvey
setup. `TOP_GROUPS` in app.js became a registry (kind, stage, status
endpoint, chips, hint). The chips come from `GET geo-status`, which checks
files only and uses `find_spec` for the `[geo]` extra, in stdlib like the rest
of the server.

**The map page (T5–T8, same day).**

- **Leaflet 1.9.4 is vendored** into `gui/static/vendor/leaflet/` (BSD-2,
  LICENSE beside it). This amends the 2026-09-24 rule "stdlib server, plain JS,
  no build step" with its first third-party front-end file. There is still no
  build step and no CDN, so the page works offline.
- **The server stays stdlib.** It reads the cached `map.json` and
  `hillshade.png` and runs `geo map --json` as a subprocess when the data must
  be made or checked. The prod install is editable (`pip install -e`), so the
  vendored files are used in place.
- **One map node per cave survives `render()`.** A detached Leaflet map fitted
  to a 0 × 0 box opens on the whole world, so the view is fitted once the node
  is in the page.
- **The hillshade window is ±6 km at 10 m/px.** ±4 km ended inside the view on
  a wide screen.
- **The choice reaches the OSZ** as source `operator`. An old OSZ's extra
  Lokalitet tokens are no longer merged back in, since the operator may have
  unticked them. A choice saved after the OSZ makes *Pripremi OSZ* stale.

**Regional names (T11).**

- **Islands come from the DGU naselja polygons.** They follow the coastline:
  the union, exploded, gives Krk at 406.7 km² (the real island is about 405).
  80 of RGI's 82 `otok` points fall in their own piece, and none falls on the
  mainland. This is `otoci.gpkg`, 79 islands, built in about 45 s.
- **D8 changes no OSZ today.** 28 SB caves are on islands (Krk 24, Cres 4), and
  all 28 already have the island in their SB Lokalitet.
- **SB neighbours:** SB 1220 gets Risnjak 2/17 and Snježnik 2/17.
- **(b) Protected areas come from Bioportal** (user's OK, 2026-12-01).
  - Source: `services.bioportal.hr/wfs`, layer
    `dzzpnpis:zasticeno_podrucje_poligoni`: 331 polygons in EPSG:3765, marked
    "Javno dostupno".
  - Kept: national, nature and regional parks and značajni krajobrazi that
    are active and public. That is 103 areas, saved as
    `zasticena_podrucja.gpkg`.
  - Names: the short `naziv` in normal case ("ZAGORSKE GORE" → "Zagorske
    gore", spaced hyphen → en dash), spelled as RGI spells it when RGI knows
    the name.
  - Several containing areas go smallest first (NP Sjeverni Velebit before PP
    Velebit).
  - Live: SB 244 → Velebit, SB 399 → Biokovo, SB 1416 → ZK Lisina. SB 1220
    is correctly outside NP Risnjak.
- **A neighbour's name must be within 75 km.** Without that cap, a
  neighbour's token matched the island Zverinac, 143 km from SB 1416.

**Sweep fixes to the finder's exclusion rules (T9).** 17 caves ran with no
failures, and every one got its hillshade (4.7–7.2 s each).

- **Generic TK25 labels are not names.** RGI has 831 points named "Jama", 306
  "Spilja" and 74 "Škola" typed `ostalo`. SB 399's pick was a "Jama" 8 m from
  its own entrance.
- **Settlement parts:** "dio gradskog naselja" slipped past the keyword
  `naselje`, which is now `naselj`. Plain `selo` and the admin types count as
  settlements too.
- **Buildings and infrastructure:** 106 of the 269 RGI types. They were checked
  against the whole list, and no natural type is hit; the stem is `skola`, not
  `skol`, which would also have excluded the islets `otočić, školj…`.
- **Impact on OSZs: none today.** Only 1 of 1,475 SB caves has an empty
  Lokalitet, and its pick is unchanged. The map's real job is reviewing and
  correcting what SB says.

Found on the way: `provision._copy_from_crospeleo` called `.is_dir()` on
`None` in prod, where there is no sibling repo. That would have crashed
`fetch-data` on an operator's machine. Fixed.

## 3N magnetic declination: Ng by cSurvey's own correction, opt-in per cave (2026-12-01)

Every nacrt was drawn in magnetic north, yet the KORAK 3a arrow read a plain
`N`. Project [0008](../stages/3N-nacrt/projects/0008-magnetic-declination/brief.md)
lets the operator tick one box per cave and get geographic north. Design
settled with the user 2026-11-29, spike accepted 2026-12-01.

**What the user decided**

| # | Decision | Why |
|---|---|---|
| D1 | The label replaces the `N` in cSurvey's own text slot above the arrow (`hnv="1"` + `text`) | an attribute change only; the layout height is unchanged |
| D2 | Magnetic reads **`Nm <survey year>`** (several years: `Nm 2024–2025`, en dash), geographic reads **`Ng`** | magnetic north drifts about 0.1°/yr, geographic does not. Spelling revised by the user 2026-12-01 from `mN`/`gN` to cSurvey's own `Nm` form. Supersedes 0004's plain `N`; already delivered nacrti keep `N` until re-run |
| D3 | Off by default, opt-in per cave (SB and Gost alike) | nothing changes for a cave unless the operator ticks it |
| D4 | The date is the session date, prefilled and editable; it blocks only when missing, unreadable, in the future or before 2010 | 55/55 real exports carry it; a gate on every cave would be noise |

**Technical calls**

| # | Call | Why |
|---|---|---|
| C1 | cSurvey's native session declination (`nordcorrectionmode="1"`, per-session `declination`); azimuths never rewritten | reversible (`off` returns to Nm within 0.01 m), raw data kept, Therion stays authoritative |
| C2 | Applied last in KORAK 2 and recalculated headlessly, not in KORAK 1 | before the import binds the sketch, a rotated centerline would misbind it; after binding, warping carries it |
| C3 | Offline WMM (`pygeomag`, WMM2010–2025) is the only production source; NOAA is a dev cross-check (`noaa_check.py`) | fail-soft, offline, no key |
| C4 | Coordinates: SB X/Y HTRS (own TM inverse, < 1 mm vs pyproj); Gost the typed X/Y; else the centre of Croatia with a note | see the sweep below for the fallback's error |
| C5 | Per-cave `deklinacija-objekt.json` in the SB leaf (Gost: the project folder), separate from the mapping | travels with the survey; resetting the mapping does not wipe it |
| C6 | Staleness from the files' own XML: a `_postp`/`_resolved` whose north disagrees with the setting makes 3a–3c stale | Drive mtimes are unreliable; self-healing |
| C7 | One value per session from that session's date, rounded to 0.01° | multi-session files get the right value each |
| C8 | Oriented plan signs (Rotable, angle ≠ 0) are turned by the same angle; upright ones (angle 0) stay upright, like the texts | warping moves a sign's point, never its angle (found by T1) |
| C9 | 3a refuses an `Ng` file on two checks: shot direction ≠ azimuth + declination (never recalculated), or a sketch-bound shot still flagged changed (`planpd c="1"`: recalculated without warping) | the first check alone passes the second case |

**Validated.** T1 on SB 1465 (107 shots), declination 5.00°: centerline and
sketch both turned 5.01° (worst point 1.3 cm, the file's rounding); profile,
lengths, depth and entrance size unchanged; a second recalc moves nothing; a
cSurvey GUI open, F9 and save kept the attributes. NOAA agreement: 3 reference
points within 0.06° (IGRF for pre-2025 dates), the 9 live intake caves within
0.005°. Spread over all 1,475 SB coordinates on 2025-06-01: 4.44°–5.15°, so
the centre-of-Croatia fallback (4.68°) is off by at most 0.47°.

**Found on the way: the headless recalc never warped.** `cPlotPlan.Calculate`
asks before warping when `ShowWarpingDetails` is on (cSurvey's default); with
no handler headless, the answer stays `DialogResult.None` and the bound sketch
is silently left behind (cPlotPlan.vb:1152-1157). `csurvey_headless.ps1 recalc`
now turns the question off for the run and restores the file's flag. This
mattered before 0008 too: 3b's recalc never carried a sketch after a shot edit.
