# Ideas backlog — cave-dossier

Implementation log for new ideas: one dated line per idea that surfaced during
development but isn't scheduled. `/wrap-up` appends here; promote to a milestone
when an idea's time comes. Nothing here is a commitment.

- 2026-08-16 — `sb inspect` could optionally emit JSON (`--json`) so later stages
  (OSZ builder) consume SB rows mechanically instead of re-reading the workbook.
- 2026-08-16 — a `sb diff-sandbox` command comparing sandbox vs live workbook row
  counts/headers would make the M1 live-vs-sandbox verification repeatable.
- 2026-08-16 — the workbook's **"Za istražit"** sheet (spotted via `sb stats`) is
  probably the caves-to-be-explored queue → a `sb next` / `sb za-istrazit` reader
  once the user confirms its semantics.
- 2026-08-16 — `Link Nacrt` / `Link Zapisnik` columns carry SUE-keyed references;
  could drive archive-file resolution cross-checks in the M2 dossier gathering.
- 2026-08-22 — after the SB restructure, SBReader gains a queue API: za-istražit
  rows = Napomena starts with "za istražit" (case-insensitive); parse the embedded
  old Broj (`za istražit, <broj>, <note>`) as a secondary handle. `cavedossier sb
  za-istrazit` lists the queue for M2.
- 2026-08-23 — OSZ fetcher: read Word content controls directly (`w:sdtContent//w:t`,
  skip `w:showingPlcHdr`, checkbox state from `w14:checkbox/w14:checked`); python-docx
  returns nothing for them. `osz-template/tools/inspect_osz.py` is a working reference.
- 2026-08-23 — put a `w:tag` on every OSZ control equal to the parser's canonical field
  name (`expert_hazards`, `location_access_text`, …) so the fetcher stops matching on
  heading text; 23 of 50 headings in v10 have no alias today.
- 2026-08-23 — snow/ice: the two presence checkboxes can retire
  `infer_snow_ice_negative` — unticked + filled Mikroklimatski section means an explicit
  `snijeg - ne` / `led - ne`, no regional guessing.
- 2026-08-23 — `onečišćenje otpadom` must also tick Opasnosti `otpad u objektu` (568
  caves in the registry — the most frequent hazard label); MES ticks two CroSpeleo
  controls at once.
- 2026-08-23 — still unstructured in the OSZ and therefore still heuristic-fed:
  Izvor koordinata (8-value vocab), Strujanje zraka + smjer, Mjerne točke as numbers,
  CO₂ method/value, Stanje otpada / Zapremnina otpada / Recentni ljudski ostaci.
- 2026-08-23 — derive **Otok** from `Lokalitet` using crospeleo-automation's ~125k-place
  gazetteer (protocol wants it whenever the object is on an island; the template
  deliberately has no field).
- 2026-08-23 — `osz-template/tools/make_mockup.py` is a working OSZ writer (controls,
  checkboxes, plain cells) — reuse it as the base for the `cave_dossier` OSZ builder in
  part 2.1b instead of starting from scratch.
- 2026-08-23 — run `check_conformance.py` as a pre-commit hook or CI step so a template
  edit that breaks a CroSpeleo vocabulary is caught the moment it lands.
- 2026-08-25 — the OSZ fetcher needs TWO readers: `w:sdt` + `w14:checkbox` for
  zapisnici filled in Word, and a text reader for the Google-Docs variant (`[x]` vs
  `[ ]`, values wrapped in `⟨ ⟩` treated as empty). Join a paragraph's `w:t` runs
  before matching either — Word and Docs split runs differently.
- 2026-08-25 — queue reader: the old Broj in `za istražit, [<broj>,] <note>` is
  optional (`Ponor Gotovž`), so parse it as a hint, never as a required key.
- 2026-08-25 — wrapping the 27 plain value cells (IME OBJEKTA, koordinate, dimenzije,
  ekipa…) in plain-text controls would unlock two things at once: `w:tag` keys for the
  fetcher and `documentProtection edit="forms"` for the distributed template.
- 2026-08-25 — trim the fixed row heights on Biospeleološki / Arheološki: the filled
  form runs to 5 pages purely on white space, and the un-floated table costs the rest.
- 2026-08-25 — set Literatura and Napomene controls to Arial 10 pt; they still fall
  back to the 11 pt document default.
- 2026-08-25 — run `check_gdocs_roundtrip.py` against a real Google Docs export once
  the first Docs-filled zapisnik comes back, and keep that file as a parser fixture.
- 2026-08-25 — `flatten_for_gdocs.py` must be re-run after every Word save of the
  `_gdocs` variant: Word re-embeds ~3 MB of fonts unless *Embed fonts in the file* is
  off in the source document.
- 2026-08-25 — SB v3.0 has **7 trailing blank rows** inside the `SO_v2_1` table (Excel
  rows 1297-1303): `sb stats` counts 1301 data rows where only 1294 are caves. A
  "drop rows with neither name nor SUE" filter in `SBReader._read_sheet` would fix the
  count everywhere at once (touches the M1 numbers recorded in STATUS/SESSIONS).
- 2026-08-25 — `cavedossier report` currently resolves one cave at a time; a
  `--queue` / `report --all` sweep over the 185 `za istražit` rows would turn the
  gating table into a worklist ("what is missing across the whole society archive").
- 2026-08-25 — 416 rows have no SUE number and 152 no `Autori nacrta`; the gating run
  over the whole sandbox (see the M2 session) is a cheap data-quality report for the
  user, independent of any single cave's dossier.
- 2026-08-26 — ~~SB's Nesređeni view over-matches "ponor"~~ → **retracted 2026-08-28**: all 5
  ponor-only rows use it as a deliberate tag ("ponor, možda kopati"). The real overlap was
  `za istražit` rows matching "ponoviti"/"neistraženo" — M fix in docs/sb-powerquery.md.
- 2026-08-26 — `cavedossier sb audit-authors`: list every `Autori nacrta` cell the splitter
  finds suspicious (placeholders, single-word entries, brackets that are not societies) so the
  column can be cleaned in one Excel pass. 108 rows carry an outside-society bracket today.
- 2026-08-26 — 47 named rows have neither a SUE number nor a Napomena flag, so they appear in
  none of SB's three views. A `report --unclassified` listing would let the user flag them.
- 2026-08-26 — 2.1d mover: at SUE assignment, propose renaming the cave's photos in
  `!!Fotografije ulaza za istražit` to `<padded SUE>_…` and moving them into the main folder.
  The staging folder is free-form named (59 files, cave-name based), so the match has to be by
  cave name, not by number. **Widened 2026-09-01**: `photos process` now also produces
  `SB_<broj>_…` copies inside the intake leaves, so the mover has two sources and one job —
  move into `!!Fotografije ulaza` and swap the `SB_<Redni broj>` prefix for the katastarski
  broj. That is the last step of 2.1d.
- 2026-08-26 — ~~give **sudjelovanje** its own Power Query view~~ → done by the user
  2026-08-28 (`S_v2_1`, sheet *Sudjelovanje*, same keyword the tool matches). Still open from
  that idea: tighten the Nesređeni filter to a word-boundary match on "ponor", which today
  drags in 8 unrelated rows.
- 2026-08-26 — ~~the 2.1d processor itself (downsize to ~1920 px / ~1.5 MB) is still to be
  written~~ → done 2026-09-01: `cavedossier photos process <Redni broj>` works per cave off
  its intake leaf and writes downsized `SB_<broj>_<Ime>_<Autor>_<n>.jpg` COPIES (Pillow, the
  `karta` extra). Still open from it: settle the **optimal output resolution** — the command
  writes copies precisely so 1920 px can be revisited (`--long-edge N --overwrite` re-cuts),
  and once it is settled the copies can replace the originals instead.
- 2026-08-26 — ~~once intake lands, wire `archive/izjave.py` scope rules into gating: a
  locality-scoped izjava must not satisfy a cave outside that Lokalitet~~ → done
  2026-08-30, without waiting on intake: the izjave dir got its own gather step
  (`Source.STATEMENTS`) and the scope rule blocks gate 1 via the new people
  registry (`people/`, `data/people/registry.json`).
- 2026-08-30 — upgrade token-form registry entries (`ABahović`) to full `First Last`
  names as they are learned — full names are what match an OSZ's spelling. `people
  check` section 3 (SB autori izvan registra) is the standing worklist: 28 real
  `N.Surname` authors after the author-vs-finder criterion landed (finders — bare
  first names, full names — are exempt from izjave and not swept). Top candidates:
  `S.Antolič` 21× (curated alias for `SKapidžić-Antolič`?), `Z.Gal` 6×,
  `B.Tadić` 2× (the SUE 575 case).
- 2026-08-26 — ~~two staged photos match no SB row~~ → resolved 2026-08-28: `rubinija` is a
  transposition of *Rubijina jama* (1214, now in `photos.manual_matches`), `kostrčani` was
  removed by the user as unidentifiable. The folder now matches 52 of 52.
- 2026-08-29 — `cavedossier intake sheet-gaps`: list Liburnija sheet rows that are caves,
  explored, carry a plaque and have no SB row — i.e. what to add to SB. Run ad hoc on
  2026-08-29 and it found exactly one (Jamorinke, added as 1311); worth a command once
  people keep adding rows to that sheet. Needs an out-of-scope list so another society's
  caves (sheet 89, Jama na Patuhovcu) are not re-raised every run.
- 2026-08-29 — five intake leaves are empty placeholders; a "leaf with no files" flag in
  `intake map` would make that visible at a glance instead of only in the file count.
- 2026-08-29 — **satellite hub** (`cave_dossier/satellites/`): a committed crosswalk
  file per satellite table + a ranked resolver, replacing the per-table bespoke bridge.
  First payoff is `sat gaps liburnija` — 117 confirmed caves the sheet has and SB does
  not. Designed in [docs/sb-liburnija-hub.md](../stages/2B-baza/docs/sb-liburnija-hub.md); unscheduled.
- 2026-08-29 — SB naming convention worth enforcing at row creation: a cave born from
  Liburnija row N always carries `LiDAR Kristal N` (as `Ime objekta` if unnamed, else in
  `Sinonimi`). Turns the sheet's local number into a legitimate key instead of a trap.
- 2026-08-29 — `Najbliže mjesto` could be a `row_defaults` entry like `Lokalitet`
  (*Veprinac* on 53 of the 55 existing LiDAR Kristal rows) — left empty deliberately
  because the sheet does not carry it; ask before guessing.
- 2026-08-29 — the ambiguity radius is flat (15 m). A *relative* rule — a rival only
  counts if it is comparably close — would be better reasoning than the absolute one;
  `EXACT_MATCH_M` covers today's cases so it was not needed yet.
- 2026-08-29 — `sat sync` reads a cached CSV export of the Google Sheet; a
  `sat refresh liburnija` that re-exports via the Drive MCP would close the staleness
  hole the README warns about.
- 2026-08-29 — promote the crosswalk from derived-per-run to a committed file once
  human overrides outgrow `config.yaml` (`confirmed_new`, `manual_matches`,
  `out_of_scope`). Types in `satellites/model.py` are already shaped for it.
- 2026-08-29 — `Literatura` (45 rows) is the cheap second satellite: same protocol,
  its own coordinate calibration run before its tolerances are trusted.
- 2026-08-30 — `karta --missing`: sweep SB for rows that have coordinates but no
  `SB_<broj>.png` in `!!Isječci karte` and fetch them one by one (rate-limited —
  each run is a server-side save on georef.hr).
- 2026-08-30 — wire 2.1c outputs into gating: the CroSpeleo-gate rules for
  `Isječak karte` / `Georef zapis` can now check `!!Isječci karte` +
  `!georef_zapisi.csv` instead of reporting *not checked yet*.
- 2026-08-30 — every georef.hr save allocates a new point ID (`--force` re-runs
  litter the registry); investigate whether the flow can detect and validate an
  existing point at the same coordinates instead of re-saving.
- 2026-08-30 — downstream adapter: crospeleo-automation discovers
  `georef_record.txt` + `map_screenshot.png` in its own run dirs; a small shim
  reading `!!Isječci karte`/`!georef_zapisi.csv` would let it skip its own
  (headed) georef run for caves this tool already covered.
- 2026-08-30 — `Jama Petrci` intake leaf is unresolved (closest: *Jama kod
  Petrci*, Redni broj 1043 at 0.87) — user says leave as is; revisit when the
  folder's cave gets its SB row or the match is confirmed.
- 2026-08-30 — headed `--debug` runs clamp the capture window to the physical
  display, so their excerpts are lower-res than headless ones; if a verified-by-eye
  full-res capture is ever needed, verify headed first, then re-run headless.
- 2026-08-30 — `osz prefill --missing`: sweep SB (analogous to the `karta --missing`
  idea above) for rows that have coordinates but no `SB_<broj>_OSZ.docx` in the
  prefill Drive dir and generate them in a batch.
- 2026-08-30 — elevation source upgrade (user): the 2.1b Z-finder samples the open
  25 m-class DMV (INSPIRE EL-COV); the user will eventually look for a **DEM10-class
  layer** for local fetching of better-resolution elevations — `geo/elevation.py`
  only needs a new tile source + `geo.elevation_source_label` when it appears.
- 2026-08-30 — converge `osz-template/tools/make_mockup.py` onto
  `cave_dossier.osz.writer` (the maintained copy of its fill primitives) the next
  time the workbench is touched, so the two cannot drift.
- 2026-08-30 — `geo locate`'s settlement screening flagged SB 651's `Lokalitet =
  Breza` as a naselje (it IS the nearest settlement, 1.26 km away) — a
  `sb audit-lokalitet` sweep over all rows would list every Lokalitet cell holding
  a settlement name, for one cleaning pass in Excel.
- 2026-08-30 — **Pristup prefill, the smart successor** (user): today's
  `config/pristupi.yaml` matches on a hardcoded (Najbliže mjesto, Lokalitet)
  pair (first rule: Veprinac/Ćićarija). The real solution is geographic —
  e.g. cluster the archive's existing OSZ approach texts by entrance
  coordinates (geoclustering model over parsed `Položaj i pristup` sections)
  so a new cave inherits the shared approach of its cluster automatically,
  with the last-turns part left to the recorder.
- 2026-08-30 — promote the session's scratch sweep harness (loads SB once, runs
  both geo finders over a stratified cave sample, prints a compact table + notes)
  into a real `cavedossier geo sweep [--limit N]` command — it found three real
  bugs in one run and is the natural data-quality report for the finders.
- 2026-08-30 — the three karta re-runs this session each allocated a fresh
  georef.hr point ID for the same caves (format migration) — the
  detect-existing-point idea above (2026-08-30, `--force` litter) got more urgent.
- 2026-08-30 — extend the documentation audience split (agent `_INDEX.md` /
  operator `README.md` / `docs/design-decisions.md`) to
  `features/csx-to-survey-pipeline` — done for cave-dossier this session; the
  csx feature's README + reference/ tree grew the same way and would benefit
  from the same operator-vs-agent separation.
- 2026-08-30 — **productionization** (user): dev is this repo on the personal
  PC, prod is the registry Drive where non-developer users work — eventually
  the tools must run FROM the prod side: distributable entry points (scripts /
  bundled runtime), cloud copies on the Drive of `data/geo/` + the OSZ template,
  and a non-developer setup guide. Consideration documented in ARCHITECTURE.md
  §"Dev vs prod" (with the portability rules to keep NOW); promote to a real
  work item when its time comes.
- 2026-09-01 — **Zaštićena područja layer → Lokalitet from protected-area
  containment** (user): add Croatian protected-area polygons (nacionalni
  parkovi, parkovi prirode, regionalni parkovi, značajni krajobrazi, park-šume,
  posebni rezervati, spomenici prirode + Natura 2000 if useful) to
  `data/geo/` as a `zasticena_podrucja.gpkg` (EPSG:3765 like every other vector
  layer), and let `geo locate` do a point-in-polygon of the entrance against it.
  When the entrance falls **inside** a protected area, that area's name becomes
  (or annotates) `Lokalitet` — e.g. an entrance inside PP Učka yields
  `Lokalitet = Park prirode Učka` — so `cavedossier osz prefill` writes it
  instead of falling back to the nearest RGI toponym.
  Open points to settle when this is picked up:
  * **Source + licence.** Bioportal / Zavod za zaštitu okoliša i prirode
    (Ministarstvo) publishes the registry of protected areas + Natura 2000 as
    WFS/SHP; needs the same provenance + attribution row in `data/README.md`
    that DGU layers have, and a branch in `geo/provision.py::fetch_data`
    (local copy → download → skip fail-soft), since it is a **different
    publisher than DGU** and cannot ride the existing AU/RGI paths.
  * **Precedence.** Must respect the standing 2.1b rule (design-decisions):
    **SB wins** — never overwrite a filled `Lokalitet`, only annotate when the
    containment disagrees. For an empty cell, decide the order between the
    protected area (containment, 0 m) and today's `geo-rgi` nearest-toponym
    fill (`_LOCALITY_APPEND_RADIUS_M = 1500`); containment is the stronger
    evidence and should probably win, with a new source label (`geo-zasticeno`)
    so `osz prefill` can show provenance the way it does for `geo-rgi`.
  * **Overlaps.** Protected areas nest (a spomenik prirode inside a park
    prirode; Natura 2000 sites overlap everything) — pick a category ranking
    or emit the most specific hit and list the rest as a note.
  * **Beyond Lokalitet.** Containment is also directly useful for the OSZ /
    CroSpeleo `Zaštita` question and for the dossier gating (a cave in a
    national park implies permit/reporting obligations) — worth exposing on
    `LocalityFinding` as its own field rather than only folding it into the
    Lokalitet string.

- 2026-09-01 — **settle the entrance-photo output resolution.** `photos process` ships at
  1920 px / 1.5 MB and writes copies precisely so this stays open; `--long-edge N
  --overwrite` re-cuts a cave for comparison. Once settled, decide whether the copies
  replace the originals in the intake leaf instead of sitting beside them.
- 2026-09-01 — **`photos process --all` / batch sweep**: process every cave whose intake
  leaf holds unprocessed photos, and every cave with something still in the za-istražit
  queue. Today it is one Redni broj at a time; the queue check already knows how to spot
  the second group.
- ~~2026-09-01 — **HEIC support** (`pillow-heif`)~~ — done 2026-10-15: `.heic`/`.heif`
  are converted; `pillow-heif` is in the `[photos]` extra.
- 2026-09-01 — `locate_filled_osz` says "nema (jednoznačan) OSZ .docx" even when the leaf
  has NO .docx at all (seen on SB 811). Harmless but reads oddly next to the ambiguity
  note — split the two messages.
- 2026-09-01 — the entrance-photo author currently comes only from the OSZ. When a cave has
  no zapisnik, `Fotografirali` in a legacy zapisnik and the intake folder's own author
  suffix (`SB_1220_…_Flavio`) are both plausible fallbacks — but both are guesses, so this
  needs the user's rule before it is wired.

- 2026-09-02 - **prod: bundled Python runtime** (Windows embeddable + get-pip, or a frozen
  build): removes the one-time "install Python 3.11+" step the launchers now guide the
  operator through. Weigh against the maintenance cost per Python bump; today the guided
  path is the deliberate choice.
- 2026-09-02 - **prod: wheel cache on the Drive** so first-run setup works without PyPI
  (fully offline machines). `pip download` per release into the version dir; setup falls
  back to PyPI when absent.
- 2026-09-02 - **prod: update notice in the launcher** - an old-version launcher (or a
  desktop shortcut to one) could detect a newer `cavedossier_*_v*.bat` in its folder and
  say so before running. Today the only signal is the filename in the folder.
- 2026-09-02 - **prod: cleanup of superseded local installs** - each version installs to
  its own `%LOCALAPPDATA%\CaveDossier\v<X>` and old ones linger (~1 GB each with venv +
  geo data). A new version's setup could offer to delete older v-dirs.
- 2026-09-02 - ~~**prod: karta on operator machines?**~~ DONE the same day (v1.2,
  user decision): setup installs [karta] + Chromium, .env gets the shared login;
  see design-decisions "Prod launchers".
- 2026-09-02 — `deliver --rollback <broj>` walking the `runs/deliver/<broj>/manifest.json`
  undo list backwards (every src→dst move, every SB cell before→after, the backup
  filename). Designed alongside the delivery step but only worth building once a
  real delivery has failed halfway and shown which half actually breaks.
- 2026-09-02 — an SB integrity check as its own command (`sb check-numbering`?):
  `Katastarski broj SUE` is dense 1…885, so `max == count`, no gaps, no duplicates
  is a cheap workbook-wide invariant. Delivery needs it as a pre-write guard, but it
  is just as useful standing alone next to `sb audit-authors` / `sb unclassified`.
- 2026-09-02 — `Arhiva` (451 loose entries under `!!!Digitalizacija/Arhiva`) has no
  convention today. If delivery starts filing leaves there as `<broj>_<Ime>/`, a
  one-off sweep proposing the same shape for the existing entries would make the
  folder navigable — same dry-run/`--apply` shape as `intake map`.
- 2026-09-02 — the OSZ v10 controls still carry no `w:tag`, so every field is
  addressed positionally (`osz/addresses.py`). The checkbox-group manifest that the
  delivery gate needs would be a second positional map; tagging the template once
  would collapse both maps into names that survive a layout change.
- 2026-09-19 — `intake map` now reports `new_entries` lines a live SB row
  contradicts (STALE OVERRIDE). The sibling rot is a line matching **no leaf at
  all**: `kurvica_na_putu_ivana` is dead config — that folder was renamed on
  Drive to `Kraljica trotoara` and matches SB 1446 on its own now. Same one-pass
  check would flag every orphan line in `intake.new_entries`,
  `intake.manual_matches` and `intake.split_folders`.
- 2026-09-19 — **vendor an OFL fallback font for the sastavnica** (Source Sans 3,
  the closest free match to Myriad Pro). Today a machine without Illustrator
  falls back to Calibri with a warning. Not urgent — such a machine is not
  drafting in Illustrator either — but it is the one prod input that does not
  ride in the bundle, and the only reason `sastavnica` is not fully portable.
- 2026-09-19 — **strip the Illustrator round-trip payload wherever else it can
  appear.** `build_blank.py` now drops `/PieceInfo` + `/Thumb` + XMP because
  Illustrator opens the embedded `.ai` in preference to the page. Any future
  tool that edits a PDF the society authored in Illustrator (a Nacrt, a legend,
  an overlay) inherits the same trap — worth a shared helper rather than a
  second discovery.
- 2026-09-19 — **carry the katastarski broj across all products in one step.**
  The sastavnica deliberately keeps `0000` and `osz prefill` never fills
  Katastarski broj, because the archivist assigns it last and edits by hand.
  Once M6's `deliver` allocates the number it could stamp SB + the OSZ + the
  sastavnica PDF together, which is the user's stated intent (2026-09-19) and
  removes the one hand-edit each of those documents still needs.
- 2026-09-19 — **`sastavnica` could read the 2.1a survey artifacts directly**
  (M5). Tlocrtna duljina, stvarna duljina and vis. razlika are survey outputs;
  today they only arrive via a filled OSZ, so a cave drafted before its zapisnik
  is completed prints four empty cells that the pipeline already knows.
- 2026-09-19 — **split `docs/commands.md` into the stage READMEs.** The 494-line
  operator view was parked verbatim at the root during the restructure; its
  per-command sections belong in the stage that owns each command (the doctor
  already enforces that every command appears there), leaving `commands.md` as
  a thin index or nothing at all. Editorial work, deliberately not mixed into a
  migration that needed auditing.
- 2026-09-19 — **`docs/module-map.md` should become generated, or go.** It was
  the feature `_INDEX.md`; `pipeline.yaml` now holds the module→stage mapping
  as data and the doctor checks it, so the prose copy is a second source of
  truth waiting to drift.
- 2026-09-19 — **split `test_audit_and_photos.py`.** It straddles `sb.audit` and
  `photos/`, so it sits in 2B on its lead subject while half of it belongs to
  4F. Splitting is a content change; it was kept out of the move commits.
- 2026-09-19 — **teach `rewrite_doc_links.py` about directory renames, or delete
  it.** git records renames for files only, so four directory links survived the
  automated pass pointing at the old path (one produced an identical relpath, so
  the tool saw no change). Fine as a one-shot that the doctor backstops — but if
  it is ever reused, that is the gap.
- 2026-09-19 — ~~a doctor check for `[X](Y)` inside `<pre>` blocks~~ — resolved
  the same day, the other way round: GitHub does not parse markdown inside a
  `<pre>` block, a fence or a code span, so the doctor was raising FALSE
  positives there. It now blanks those regions before scanning for links.
- 2026-09-19 — **prod coverage for more commands.** `karta`, `osz backfill` and
  `report` are stable enough to ship as Drive launchers; adding one is two edits
  (`PROD_COMMANDS` + a `switch` branch in `bootstrap.ps1.template`).
- 2026-09-20 — **headless import for KORAK 2–3** (3N): the same PowerShell driver can do
  `Load(FixTopoDroid)` → `SaveTo`, folding "open `_pp` in cSurvey, Save As" into the launcher.
- 2026-09-20 — **MCP over the driver** (3N): `reference/mcp-blueprint.md` Stage 1 no longer needs a
  build; a stdio server can shell out to `csurvey_headless.ps1` per tool call.
- 2026-09-20 — **dimensions → 4S / 5D** (3N→4S): `SB_<broj>_dimenzije.json` from the finishing step
  should feed the sastavnica's Duljina/Dubina cells and the dossier report (bridge B10).
- 2026-09-20 — **entrance rule guard** (3N): "highest station = entrance" is wrong for ponors and
  some horizontal caves; the finisher must warn when origin ≠ highest or stations tie.
- 2026-09-20 — **KORAK 3 on a second machine** (3N, project 0004 close-out): an operator machine with
  cSurvey installed double-clicks the published `csurvey_3_dovrsi_nacrt.bat` on SB 1103 and sends the
  console output — proves `CSURVEY_DIR`/printer portability and that `powershell -STA` is there.
  Deferred by the user 2026-09-20 ("we will test the device later").
- 2026-09-24 — dashboard: a **Dosje** view that runs `report --json` for the current
  cave and draws both gates as a checklist, instead of printing text into Ispis.
- 2026-09-24 — dashboard: `report` and `sb inspect` take a name/SUE/plaque, not the
  Redni broj, so the page prefills the leaf's name. A `--broj` lookup on both would
  make them follow the cave picker exactly.
- 2026-09-24 — dashboard: a prod launcher (`CaveDossier nadzorna ploca.bat` on the
  Drive) once operators should use it; the page already works from the prod bundle
  except 3N, which then needs `CSX_TOOLS` pointed at the Drive kit's payload.
- 2026-09-24 — dashboard: optional SSE instead of 400 ms polling, and a "follow the
  3N chain" mode that pre-selects the next KORAK from the cave's files.
- 2026-10-02 — cSurvey on the Drive: the copy is at `!!!Digitalizacija/Software/csurvey64` and
  drives headless from `G:` (after the `UnsafeLoadFrom` fix). Remaining: publish the csx kit so
  the `.bat` launchers carry the new driver + ps1; optionally let `build_csx_kit.py` check
  the folder exists, and test a cold start on a second machine (Drive streaming).
- 2026-10-02 — 4S: with no dimensions file, the sastavnica's Dubina falls back to the OSZ's
  **Visinska razlika** before its Dubina (`_set_first` order in sastavnica/prefill.py), and
  prints it unsigned. Now that `osz prefill` fills both cells, decide whether Dubina should
  come first.
- 2026-10-02 — stage labels vs working order: 4S is built inside 3N's KORAK 3c and 4O/4I run
  before 3N for a cave. The dashboard nav follows the working order; whether to renumber the
  repo stages (e.g. 4S → part of 3N, or OSZ before Nacrt) is an open repo-wide decision.
- 2026-10-02 — dashboard workflow: "Pokreni sve zastarjelo" (run every stale step in dependency
  order with one confirm), and a per-cave history from `runs/gui/*.log`.
- 2026-10-02 — dashboard: the cave list could carry each cave's workflow summary (done/stale
  counts) so the picker itself shows which caves need attention.
- 2026-10-02 — 3N: the Borders sequence/fill-join rendering fact (cItemFreeHandArea.vb:193-195) belongs in
  `stages/3N-nacrt/reference/` drawing docs once project 0005 closes.
- 2026-10-02 — 3N: entrance dimensions could also run on the raw `_pp.csx` (walls are `name="wall" outline="1"`
  lines) if the OSZ ever needs them before the Nacrt is finished.
- 2026-10-03 — 3N: `tdx-mapping-workbench.html` export builds the json from scratch (points/lines/areas/generic
  only) and silently drops `postimport` — the red centerline and every predefined file setting. Make it carry the
  loaded `postimport` through, or warn on export.
- 2026-10-03 — 3N: fonts (`citemfont`/`cfont` design properties) are nested `<font>` elements, so
  `postimport.designproperties` can't set them; add a font form when the user names a font to predefine.
- 2026-10-03 — 3N: optional "open in cSurvey" launcher that checks the app settings, then starts the Drive copy
  of cSurvey with the `_lt` — only if priming once turns out not to stick in practice.
- 2026-10-03 — dashboard in prod: `state.tools_dir()` finds 3N tools only in the repo or via `CSX_TOOLS`; fall back to
  the Drive kit's `csurvey_alati/` so the 3N tab and the Mapiranje page work from an operator's bundle.
- 2026-10-03 — 3N Mapiranje: the workflow graph could turn KORAK 1/2 amber itself when `tdx-mapping-objekt.json`
  is newer than `_pp`/`_lt` (today only the mapping page says so).
- 2026-10-03 — 3N Mapiranje: a "make this the default" path (cave override → shared `tdx-mapping.json`) for a
  tweak that proves itself, via a reviewed repo change + `/publish`, never from the page.
- 2026-10-03 — 3N: `preprocess_tdx_csx.py` crashes with `charmap` on the warning sign in its output when stdout is a
  non-UTF-8 pipe (fine in a console and in the dashboard, which sets PYTHONIOENCODING); reconfigure stdout.
- 2026-10-03 — 3N Mapiranje: draft a first-pass mapping for the speleo 2 symbols without a proper cSurvey sign
  (29 points, 10 lines, 10 areas) for the user to accept or change (nearest sign, or a text label).
- 2026-10-03 — 3N Mapiranje: the two KORAK 1 switches (line subtypes, -area suffix) sit in the KORAK 2 "Uvozne
  postavke" card; move them into the KORAK 1 section if it confuses.
- 2026-10-03 — dashboard: tooltip (`title`) texts still carry em dashes; route them through `hrDash` too.
- 2026-10-03 — Brze radnje: optional read-only "Geo provjera" (geo locate + kota) beside "Provjeri objekt".
- 2026-10-03 — dashboard: warn on the page when the server is older than the static files (a stale server answers
  new pages with "Nepoznat zahtjev.").
- 2026-10-03 — 3N `decide_entrance`: when the plan and profile entrance signs disagree, prefer the one
  that agrees with the highest station (today the plan wins; Tavnjak's plan sign sits on a ledge 20 m
  down the shaft). Prototype in project 0005 already does it; **accepted by the user 2026-10-03** - do it in phase 3 with a test.
- 2026-10-03 — 3N: walls merged by hand AFTER KORAK 2 (in the `_lt`) get no turn/order fix: KORAK 2's menu hides
  `_lt` files and a drag-drop writes `_lt_lt`. Rarer now that KORAK 2 merges; if it bites, call `wall_orient.fix`
  from `nacrt_finish.py` (KORAK 3) as a safety net.
- 2026-10-03 — 3N wall merge: wall strokes sketched beyond the last station (sp7 plan's far end) are left out as
  unseen; a rule for strokes that continue a merged wall end to end could take them in.
- 2026-10-03 — 3N: possible cSurvey import bug (inferred from code, untested): TopoDroid writes reversed lines already
  flipped and cSurvey reverses when `reversed=0`, so the flag has no effect - pit/overhang ticks may land on the wrong
  side for strokes the surveyor reversed on the phone. Check on a real reversed pit line.
- 2026-10-03 — 3N: the live `_lt_fin` files finished before today (SB 1103, 1256) carry no
  `entrance_size`; re-run KORAK 3a + 3b for them before `osz prefill` is expected to fill the entrance cells.
- 2026-10-03 — prod: `/publish` the csx kit AND the prod bundle together: KORAK 3 needs `entrance_dims.py`,
  KORAK 4 (`csurvey_4_upisi_osz.bat`) needs the `cavedossier_osz_backfill_v*.bat` launcher beside it.
- 2026-10-04 — dashboard 3a sheets: draw the scale bar and north arrow too (today the plan box shows
  empty room where 3a puts them), and the station labels the PAD_M margin is for.
- 2026-10-04 — dashboard: the same sheets could already show on the KORAK 2 card from the `_prep`
  (the user: KORAK 2 does not change the proportions much), so the drafter sees the scale before correcting.
- 2026-10-04 — 4O `osz provjera`: a prod launcher (`cavedossier_osz_provjera_v*.bat`, PROD_COMMANDS +
  the bootstrap label) so operators without the dashboard get the list too; and maybe print it at the
  end of `osz prefill` as well.
- 2026-10-04 — `osz/provjera.py` REQUIREMENTS mirrors the OSZ-sourced rules of `dossier/gating.py` by
  hand; once 5D reads the OSZ through `osz/reader.py`, derive one from the other so they cannot drift.
- 2026-10-04 — registar udruga: use it beyond 4S Istražili — `osz prefill`/`osz provjera` could flag an
  Istražile udruge entry that resolves only through a *wrong* alias (SB 1328's "SO Sv. Jakov Bitelić" for a
  Speleo sekcija) and suggest the CroSpeleo canonical; 2B's Liburnija `OWN_SOCIETY` prefix test could go through `find`.
- 2026-10-04 — registar udruga: confirm the short forms the HPS rule could not settle (SO Kamenar, SO Sv. Mihovil,
  SOŽ Gospić, SD Veles …).
- 2026-10-04 — registar udruga: editing from the dashboard's Udruge page (today read-only; `societies.json` by hand).
- 2026-10-04 — `ARCHITECTURE.md` bridge catalog has two rows labelled **B12** (`osz backfill` and `people list/check`) — renumber one.
- 2026-10-07 — 3N import: cSurvey gallery SVGs declare the w3.org DTD and .NET fetches it during import → "(429) Too Many Requests" (seen in headless runs). Check whether operators hit it in the GUI; a KORAK 0 fix could disable DTD resolution or point the install at a DTD-stripped copy of the gallery.
- 2026-10-07 — 3N themes: guard against item transparency on themed signs/meander (style-None pen + transparency crashes cSurvey, `cPen.vb:1018-1023`): warn in KORAK 2/3 or fall back to an invisible-colour pen.
- 2026-10-07 — 3N themes: `preprocess_tdx_csx.py` built-in fallbacks/docstring still say debris→blocks and water-drip→waterfall while `tdx-mapping.json` says breakdownchoke / water-flow +180°.
- 2026-10-07 — 3N themes: `blocks` area tile is large and rotates at random, so its scatter is uneven on some seeds; a smaller tile (few stones) or fixed angle.
- 2026-10-07 — 3N themes: themed line pens write fixed widths, so per-scale `Base*LinesScaleFactor` rules no longer reach them; consider leaving width 0 where cSurvey's built-in width logic suffices.
- 2026-10-07 — 3N themes: mockup `ice`/`stalagmite` items have no `<seed>`, so every print scatters differently; give the generator seeds.
- 2026-10-07 — 3N themes: cSurvey's TopoDroid mapping sends `water-flow:intermittent` to `waterflow`; consider keeping its own name in `tdx-mapping.json` (the theme already handles it by TopoDroid name).

- 2026-10-07 — 3N themes: ice prints bolder than drawn because cSurvey outlines each tile shape with a one-device-pixel pen (0.375 pt, already the floor; tried `BrushLinesScaleFactor` in every options profile in r12, no change). Only the artwork can fix it: thinner ice arms.
- 2026-10-07 — 3N mapping: user asked for mud (P23) to take sand's (P32) symbol — a shared mapping change (mud → sand instead of clay) via `/csurvey-defaults`, not yet done.
- 2026-10-07 — 3N Mapiranje simbola: the theme previews draw line units on a straight line only; a short curved sample would show the "units on curves" limit before printing.
- 2026-10-07 — 3N themes: items drawn in cSurvey after KORAK 2 keep cSurvey's look; KORAK 3 (nacrt_finish) could re-run `korak2_step` before printing so they get the theme by target (T5 follow-up).
- 2026-10-08 — 3N themes: in `crno-bijelo` the dotted shot line on SB 1103 stays orange-brown — find which cSurvey setting draws it (not a `monochrome`-blackened centerline colour) and add it to the theme's centerline overrides.
- 2026-10-08 — 3N themes: once the user's reference survey exists, let `theme_round.py` print it instead of (or next to) the generated mockup, so every round is judged on the same real drawing.
- 2026-10-12 — 3N themes: build the cave area from every wall kind plus closed `abyss-entrance` rings as a hidden cave-border item, every wall a line with its own look (accepted in principle; `stages/3N-nacrt/projects/0007-symbol-themes/findings/walls-and-clipping.md` §4); KORAK 3 must rebuild it after edits.
- 2026-10-12 — 3N KORAK 2: items on a pit ledge (between the abyss-entrance rim and the bottom walls) are still cut until the ring joins the cave area; a geometric rule ("mostly outside the outline → not cut") is the fallback if the ring rule is not enough.
- 2026-10-12 — 3N KORAK 1: a save named `_prep` by the operator looks like KORAK 1 output; KORAK 2 could warn when the pre-import file beside it has no KORAK 1 traces (labels `!`/`+`, mapped names).
- 2026-10-12 — 3N tools: `preprocess_tdx_csx.py` crashes printing its ⚠ warning when stdout is a cp1252 pipe (Git Bash); `sys.stdout.reconfigure(errors="replace")` would make it pipe-safe.
- 2026-10-22 — 6P: the `/` filler pass (design Step 2) — after the gate, every non-obligatory OSZ field still showing its placeholder gets `/`, and `osz/reader.py` must read a lone `/` back as EMPTY first. Left out of the first `deliver` slice on purpose.
- 2026-10-22 — 6P: the first SB rehearsal run hung once after Excel had saved (no EXCEL.EXE left, python idle); the instrumented re-run did not reproduce it. If it recurs on a real delivery, add a watchdog around `app.quit()` in `write_row_via_excel_com` — the save has already happened at that point.
- 2026-10-22 — 6P: a stored archivist sign-off (who confirmed, when) in the manifest — today the job log in `runs/gui/` is the only trace of who clicked. Worth it once more than one person delivers.
- 2026-10-22 — 6P: `deliver` for an Illustrator-route cave whose Nacrt was saved under a name other than `SB_<broj>_nacrt.pdf` finds no Nacrt; a picker on the 6P page would let the archivist point at the right PDF.
- 2026-10-22 — 6P → prod: a `cavedossier_predaja_v<X>.bat` launcher (or the dashboard in prod) once the first live deliveries have run from dev; needs the `[sb-write]` extra on the archivist's machine.
- 2026-10-22 — 0P dashboard: lightbox images now come at 800 px (`THUMB_SIZES` gained 800 for the 6P Nacrt preview; a 1600 request used to snap to 480).
- 2026-10-22 — prod dashboard: show the running prod version (PROD_VERSION.txt) on the page, and say when a newer `v<X>` sits on the Drive — today only the next double-click notices.
- 2026-10-22 — prod dashboard: the launcher could offer a desktop shortcut to `SurveyScraper5.bat` on first run (KORAK 0 already makes one for cSurvey).
- 2026-10-22 — prod dashboard: a stopped server leaves an open tab with a red banner; a tray icon (pystray) would make "is it running" visible, if operators find the banner confusing.
- 2026-10-22 — prod: `tdx-processing-protocol.md` still walks the retired `.bat` kit step by step; rewrite it around the dashboard's 3N page once operators have switched.

- 2026-10-23 — 6P: a delivered cave can't be topped up. `deliver` returns "već predan" before planning any SB fill, so a fill rule added later (Z/Zagađenost/Ledenica, after 902) doesn't reach caves already delivered. A `deliver --dopuni <broj>` could run `osz_fills` over the archived `<broj>.docx` and write only the empty cells.
- 2026-10-23 — SB 897: Zagađenost `DA`, but the OSZ ticks no pollution box and its narrative says *Nema*; one of them is wrong.
- 2026-11-09 — 1T field app revived as an idea: entrance photos + offline voice memos → the leaf, Whisper transcripts waiting at 4O, Kotlin + WorkManager, Apps Script relay to the Drive; plus ten follow-ons (entrance duplicate warning, izjava check in the field, pločica OCR, TopoDroid bridge…). Stored, not scheduled: [stages/1T-teren/projects/0001-field-app/brief.md](../stages/1T-teren/projects/0001-field-app/brief.md).
- 2026-11-25 — Gost → prod: the guest page ships inside the dashboard bundle at the next `/publish`. A guest on their OWN laptop still needs a launcher that does not assume the Estavela Drive (a `SurveyScraper5_gost.bat`, or a zip with the venv bootstrap + cSurvey), plus the KORAK 0 cSurvey settings.
- 2026-11-25 — Gost: "Spakiraj za slanje" — zip the project's nacrt + survey files for the guest to take home.
- 2026-11-25 — Gost: "adopt" a guest project into the archive later (make an SB row, move the folder to `!Za digitalizirat` as `SB_<broj>_…`).
- 2026-11-26 — Gost page polish: hide the intro note and the "Novi projekt" card in the Mapiranje view; the "?" help is a tooltip + toast there, not the main page's popover.
- 2026-11-29 — 3N headless import of a RAW TopoDroid file fails on any sign: cSurvey's sign gallery loads SVGs whose DOCTYPE points at the w3.org SVG DTD, and w3.org answers 429 (Too Many Requests) to .NET's XmlUrlResolver (`cClipartPlaceholder..ctor` → `XmlDocument.Load`). The GUI path may hit it too when throttled. Fix idea: KORAK 0 strips the DOCTYPE from the install's gallery SVGs (or a local DTD), then a headless KORAK 1→import becomes possible.
- 2026-11-29 — 3N cross-sections: a profile marker (`cItemProfileCrossSectionMarker`) for sections cut in the profile; they are placed, but keep TopoDroid's drawn line.
- 2026-11-29 — 3N cross-sections: ~~the 4 × 4 m reference cross~~ – done 2026-12-01: hidden, redrawn as a 1 m red cross with the shot's name (xsections `_style`). Still open: make cross size, colour and label size knobs in the postimport mapping if anyone asks.
- 2026-11-29 — 3N cross-sections: TopoDroid station sections (`xs-`/`xh-` plots) arrive with no shot (`station=` is not read, topodroid-zip-and-csx-format.md) – no marker possible; could bind them to the station's nearest shot in KORAK 2.
- 2026-11-29 — Project 0008 (declination): its headless recalc after import is safe for sections (a saved file does not warp them, checked), but check a rotated cave with sections once: the marker turns with its shot, the section drawing must not rotate.
- 2026-12-01 — cSurvey start-up is CPU-bound .NET JIT, not the survey or the network: ~20 s to the window with or without a file (17.8 s CPU of 18 s). `ngen install …\CaveDossier\csurvey64\cSurveyPC.exe` (admin, once, several minutes) halved it to ~10 s on the dev laptop; all 44 assemblies then load as native images, so the remaining 10 s is cSurvey's own start-up work. Opening a file in an already running cSurvey is impossible (`IsSingleInstance = false`, no IPC; a dropped .csx becomes an attachment). Done 2026-12-01 as the dashboard button 3N › cSurvey na ovom računalu › Ubrzaj pokretanje cSurveya (`csurvey_ngen.py`). Still open: have `csurvey_local.py install` say "re-run NGen" when it refreshes the copy.
- 2026-12-01 — 4G map: DGU's TK25 WMS carries a faint repeated "GEOPORTAL" watermark (256 px tiles too, TK25 and TK25_NOVI). Check whether DGU's WMTS (or another TK25 endpoint) serves it clean before T6 ships the map.
- 2026-12-01 — 4G map: the DMV (20 m EL-COV) has ~500 m block seams and triangle facets in the raw grid; the hillshade smooths them (σ ≈ 28 m). If a finer open DEM (LiDAR) becomes available for the society's area, the map's hillshade is the first consumer.
- 2026-12-01 — 4G map: an edge-of-map arrow pointing at a regional name's label point (they lie up to 30 km off); for now they live only in the list.
- 2026-12-01 — 4G map: let the operator type a Lokalitet name RGI does not have (today only SB's own unmatched tokens can be ticked).
- 2026-12-01 — 4G map: declutter colliding labels (SB 1220: Cajtige / Cajtnik overlap at the default zoom).
- 2026-12-01 — Bioportal's WFS (`services.bioportal.hr/wfs`) also publishes `dzzpnpis:katastar_speleoskih_rh` (a speleological cadastre layer) — worth a look for the registry (cross-check against SB, positions, names).
- 2026-12-01 — 3N declination (0008): relabel already delivered nacrti (`N` → `Nm <year>`) on their next re-run, or by a batch.
- 2026-12-01 — 3N declination: the 4S Illustrator route has no cSurvey arrow – put the declination and the north type into the sastavnica, or a note.
- 2026-12-01 — 3N declination: `inspect_survey.py` could report the session dates, declination and nordcorrectionmode.
- 2026-12-01 — 3N declination: WMM2030 lands Dec 2029 – bump pygeomag and extend the D4 upper bound (`MODEL_LAST` in declination.py).
- 2026-12-01 — 3N declination: the 3a refusal prints on stderr with `°`/`–`; a cp1252 console garbles them (the dashboard is UTF-8 and fine).
