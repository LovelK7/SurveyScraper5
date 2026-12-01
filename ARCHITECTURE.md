# SurveyScraper5 — pipeline architecture

The canonical map of the app. Part numbers below are **the** reference vocabulary —
use them in docs, STATUS.md, session logs, and conversation ("4O" always means
the OSZ builder). This is an early-stage plan: parts get built step by step, details
firm up as real usage accumulates.

## Contents

- [What the app produces](#what-the-app-produces)
- [The two main parts](#the-two-main-parts)
- [Part map](#part-map)
  - [Two routes to the Nacrt — cSurvey and Illustrator](#two-routes-to-the-nacrt--csurvey-and-illustrator)
- [Bridges — the scripts between the nodes](#bridges--the-scripts-between-the-nodes)
  - [Map 1 — everything that flows INTO SB](#map-1--everything-that-flows-into-sb)
  - [Map 2 — producing the field kit (SB → prefilled zapisnik)](#map-2--producing-the-field-kit-sb--prefilled-zapisnik)
  - [Map 3 — identity, photos, readiness](#map-3--identity-photos-readiness)
  - [Bridge catalog](#bridge-catalog)
  - [Chains — whole journeys, bridge by bridge](#chains--whole-journeys-bridge-by-bridge)
- [Key facts that shape the design](#key-facts-that-shape-the-design)
- [Dev vs prod — a duality to design for](#dev-vs-prod--a-duality-to-design-for-first-slice-shipped-2026-09-02)
- [Milestones (stage 2)](#milestones-stage-2)

## What the app produces

From raw cave-exploration data to two final products per cave:

- **OSZ** — *osnovni speleološki zapisnik*, the common cave file (DOCX). Aggregates
  everything known about the cave: primary data from SB, survey results, field
  descriptions/photos, isječak karte.
- **Nacrt** — the survey map (vector PDF), produced from the TopoDroid survey.

Delivered (with entrance photos) into dedicated Google Drive archive dirs — the same
dirs the separate crospeleo-automation tool later consumes to submit the cave to the
national CroSpeleo cadastre. **SurveyScraper5 is the upstream producer; crospeleo-
automation is the downstream submitter.** Design every delivery format for that
continuity (SUE-prefixed filenames, OSZ labels its parser recognizes).

## The two main parts

<pre>
      <a href="#stage-1t">1T</a> TEREN (mobile, PARKED)                  <a href="#stage-2b">2B</a> SPELEO BAZA — the registry
┌──────────────────────────────────┐      ┌────────────────────────────────────────┐
│ voice → text cave description    │      │ SB · Svi objekti — THE MASTER          │
│ photos of the cave and entrance  │ Drive│   coordinates · names · lifecycle      │
│ TopoDroid .tdx over Bluetooth    │ queue│ satellite tables — Liburnija ·         │
└────────────────┬─────────────────┘  ──→ │   Literatura · Katastar RH, joined on  │
                 │                        │   shared keys, never a local row id    │
                 ▼                        └───────────────────┬────────────────────┘
   the cave's intake leaf on the Drive                        │
   SB_&lt;broj&gt;_…    ◄────── [<a href="#b2">B2</a>] ────────────────────────────── │ every stage below
                 │                                            │ reads its SB row
                 ▼                                            ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│ PER-CAVE PRODUCTION — peers, not a hierarchy                                     │
│                                                                                  │
│   <a href="#stage-3n">3N</a> nacrt        ──→  Nacrt PDF + dimensions              [<a href="#b10">B10</a>] (M5)            │
│   <a href="#stage-4g">4G</a> geo          ──→  lokalitet · kota ulaza              [<a href="#b4">B4</a>] [<a href="#b5">B5</a>]             │
│   <a href="#stage-4i">4I</a> isječak      ──→  excerpt PNG in !!Isječci karte      [<a href="#b3">B3</a>]                  │
│   <a href="#stage-4o">4O</a> osz          ──→  SB_&lt;broj&gt;_OSZ.docx + dopune-sb.csv  [<a href="#b6">B6</a>] [<a href="#b7">B7</a>]             │
│   <a href="#stage-4f">4F</a> fotografije  ──→  renamed entrance photos             [<a href="#b8">B8</a>]                  │
│   <a href="#stage-4s">4S</a> sastavnica   ──→  the Nacrt title block               [<a href="#b13">B13</a>]                 │
│   <a href="#stage-5o">5O</a> osobe        ──→  registar osoba ↔ izjave za katastar [<a href="#b12">B12</a>]                 │
└───────────────────────────────────┬──────────────────────────────────────────────┘
                                    │  everything gathered
                                    ▼
               ┌─────────────────────────────────────────────┐
               │ <a href="#stage-5d">5D</a> DOSJE — one verdict per cave       [<a href="#b9">B9</a>]  │
               │   the CroSpeleo gate (izjave included)      │
               └─────────────────────┬───────────────────────┘
                                     │  the SUE gate is 6P's own
                                     ▼
               ┌─────────────────────────────────────────────┐
               │ <a href="#stage-6p">6P</a> PREDAJA — katastarski broj, file every   │ ──→ SB write-back
               │ artifact under it, SB write-back  [<a href="#b11">B11</a>] M6  │     (the only WRITE)
               └─────────────────────┬───────────────────────┘
                                     ▼
              Drive archive dirs: OSZ · Nacrt · entrance photos
                                     ▼
              (downstream: crospeleo-automation → CroSpeleo cadastre)
</pre>

*Every part number and every `[B#]`/`[H#]` label above is a link — parts jump to their
[part-map](#part-map) row, bridge labels to the [bridge catalog](#bridge-catalog) row that
names the exact command.*

## Part map

### The labels

Stage labels are **`<digit><letter>`**: the digit is the position in the
pipeline, the letter is the Croatian name of the thing. The folders under
`stages/` therefore list in the order data flows, and `4O` says "OSZ" without a
lookup. The old part numbers are kept in the table below and throughout the
historical logs, which were migrated verbatim.

| New | Old | Stage |
|---|---|---|
| <a name="stage-0p"></a>**0P** | — | [platform](stages/0P-platform/README.md) — config, the workspace anchor, the CLI, the `gui` dashboard over every stage |
| <a name="stage-1t"></a>**1T** | 1 | [teren](stages/1T-teren/README.md) — field capture (parked) + the intake-dir contract |
| <a name="stage-2b"></a>**2B** | 2.2a + 2.2b | [baza](stages/2B-baza/README.md) — SB master + satellite tables |
| <a name="stage-3n"></a>**3N** | 2.1a | [nacrt](stages/3N-nacrt/README.md) — csx-to-survey |
| <a name="stage-4g"></a>**4G** | part of 2.1b | [geo](stages/4G-geo/README.md) — locality + kota finders |
| <a name="stage-4i"></a>**4I** | 2.1c | [isjecak](stages/4I-isjecak/README.md) — isječak karte |
| <a name="stage-4o"></a>**4O** | 2.1b | [osz](stages/4O-osz/README.md) — the OSZ builder |
| <a name="stage-4f"></a>**4F** | 2.1d | [fotografije](stages/4F-fotografije/README.md) — entrance photos |
| <a name="stage-4s"></a>**4S** | 2.1e | [sastavnica](stages/4S-sastavnica/README.md) — the Nacrt title block |
| <a name="stage-5o"></a>**5O** | part of 2.1 | [osobe](stages/5O-osobe/README.md) — registar osoba + izjave |
| <a name="stage-5d"></a>**5D** | 2.1 | [dosje](stages/5D-dosje/README.md) — the dossier model and the CroSpeleo gate (the SUE gate is 6P's, since 2026-10-22) |
| <a name="stage-6p"></a>**6P** | M6 | [predaja](stages/6P-predaja/README.md) — the last gate: the archivist's review, then one click stamps the katastarski broj into Nacrt + OSZ + SB and files everything (built 2026-10-22, not yet run live) |

Note what the renumbering fixed: the dossier builder used to be **2.1**, the
umbrella number the whole feature was named after, with everything else nested
beneath it. It is now **5D** — it *consumes* stages 1–4 rather than containing
them. And 2.1a, a 95-file survey pipeline, is no longer a sibling of 2.1c, a
seven-module map screenshot.

| Part | What it is | Where it lives | Status |
|---|---|---|---|
| <a name="part-1"></a>**1T** <sub>(was 1)</sub> | Field mobile app (Android): voice→text description, photos→cloud, receive TopoDroid `.csx`, upload everything to Drive queue dirs | not started — to be built in Android Studio (via Gemini); user has a prior app to reuse as context | **PARKED** (manual workflow suffices; its only design interface is the intake dir contract, settled at [5D](#stage-5d)'s M2) |
| <a name="part-2"></a>**2** | Stationary local app for postprocessing, run from VS Code (no GUI yet — function over form) | `stages/` below | **ACTIVE** |
| <a name="part-21"></a>**5D** <sub>(was 2.1)</sub> | Dossier builder — gathers all available data per cave, with warning/blocker gating (e.g. missing author izjava) | [5D](stages/5D-dosje/README.md) | in development |
| <a name="part-21a"></a>**3N** <sub>(was 2.1a)</sub> | csx-to-survey: TopoDroid TDX/CSX → processed survey → Nacrt (PDF/vector). Also yields cave dimensions → SB | [3N](stages/3N-nacrt/README.md) — its own stage; integration via artifacts (Nacrt PDF + dimensions), never imports | operational (semi-manual pipeline) |
| <a name="part-21b"></a>**4O** <sub>(was 2.1b)</sub> | OSZ builder: fills the society's blank OSZ template (SB primary data + [3N](#stage-3n) results + field data + the [4I](#stage-4i) excerpt). `cavedossier osz prefill <Redni broj>` delivers `SB_<broj>_OSZ.docx` prefilled from SB + the `geo/` finders (locality via DGU/RGI, kota via the open DMV grid) with the excerpt embedded; `cavedossier osz backfill` reads a FILLED zapisnik back and proposes the SB backfill (pločica, ime→sinonimi, duljina/dubina, godina, autori via the alias registry) as a review CSV (now `osz dopune`); `cavedossier osz provjera` lists the obligatory zapisnik fields still empty, those 3N's sastavnica reads first | [4O](stages/4O-osz/README.md) — with the finders in [4G](stages/4G-geo/README.md) | **prefill + backfill operational** (2026-08-30); real-zapisnik validation + the CroSpeleo-field reader (checkbox groups) pending |
| <a name="part-21c"></a>**4I** <sub>(was 2.1c)</sub> | Isječak karte: map excerpt from georef.hr (HTRS96 coords → marker-centered PNG + record text). `cavedossier karta <Redni broj>` delivers `SB_<padded broj>.png` + a `!georef_zapisi.csv` row into the shared `!!Isječci karte` Drive dir | [4I](stages/4I-isjecak/README.md) — ported from crospeleo-automation 2026-08-29 | **operational** (M3 done) |
| <a name="part-21d"></a>**4F** <sub>(was 2.1d)</sub> | Entrance-photo processing, per cave, in three hops: a cave's photos arrive either in its `SB_<Redni broj>_…` **intake leaf** or in the `!!Fotografije ulaza za istražit` staging queue (`photos pull-staged` moves the queued ones into the leaf, creating it if needed); `photos process` then downsizes them (~1920 px / ~1.5 MB) into `SB_<broj>_<Ime>_<Autor>_<n>.jpg` copies, the author taken from the OSZ cell *Autor fotografije ulaza*; finally the **mover** files them into `!!Fotografije ulaza` under the archive convention `<padded SUE>_<ime>_…_<autor>.jpg`, which can only happen once the cave earns its SUE number. That move is manual today and routinely forgotten, so the tool also **flags staged photos whose cave already has a SUE number** — the leak that leaves old photos in the queue forever | [4F](stages/4F-fotografije/README.md) | matcher + staleness guard done 2026-08-28 (that staging sweep is finished and no longer run); **per-cave downsize + rename done 2026-09-01** (`photos process`, copies only); the mover into `!!Fotografije ulaza` under the katastarski broj is the remaining step |
| <a name="part-21e"></a>**4S** <sub>(was 2.1e)</sub> | **Sastavnica prefill** — the Nacrt's title block (template v2: logo + 16 cells: numbers, name, koordinate, kota, lokacija, duljine/dubina, mjerilo, crtali/mjerili/ekipa/istražili, nacrt uredio, datum), prefilled from SB + the cave's filled OSZ + the geo finders. `cavedossier sastavnica <Redni broj>` delivers `SB_<padded broj>_sastavnica.pdf` into the cave's intake leaf, beside its OSZ. Serves **route B** below — the drafter places it into the Illustrator document instead of typing sixteen values by hand | [4S](stages/4S-sastavnica/README.md), template workbench in [template-workbench/](stages/4S-sastavnica/template-workbench/README.md) | **operational** (2026-09-19, same day as its design) — nine cells from SB alone, fifteen once the cave's zapisnik is filled; validated live on SB 1220 + 811. Rules + decisions: [sastavnica-design.md](stages/4S-sastavnica/docs/sastavnica-design.md). Outside the M-ladder — needs only M1 |
| <a name="part-22"></a>**2B** <sub>(was 2.2)</sub> | **Registry communication** — everything the app knows about *which caves exist*. Not a side channel: [5D](#stage-5d) cannot start a dossier without it, and every finished dossier ends by writing back into it | [2B](stages/2B-baza/README.md) | in development |
| <a name="part-22a"></a>**2B** <sub>(was 2.2a)</sub> | **SB (Speleo baza)** — the master registry of all caves (discovered + to-be-explored), an `.xlsm` on the Drive mount. Source of coordinates/year/etc. for the OSZ; updated with new data (dimensions) once a survey is finished. Everything else in the app treats it as ground truth | [2B](stages/2B-baza/README.md) — module `sb/` | **M1 ✅**; write-back at M6 |
| <a name="part-22b"></a>**2B** <sub>(was 2.2b)</sub> | **Satellite tables** — SB is the master but not the only table holding cave data. The *Liburnija* Google Sheet (the LiDAR Kristal table, live and edited in the field), plus `Literatura` and `Katastar RH` inside the workbook. None carries an SB row number, so they are joined on shared keys (pločica → `LiDAR Kristal N` synonym → coordinates), **never on a local row id**. `sat sync` compares a satellite against SB and emits four review lists a person carries out — it never writes to either side. This is how a LIDAR candidate becomes an SB row, and how the field sheet learns what happened to it | [2B](stages/2B-baza/README.md) — module `satellites/`; design in [sb-liburnija-hub.md](stages/2B-baza/docs/sb-liburnija-hub.md) | **operational** — 126 rows entered SB from Liburnija 2026-08-29 |

### Two routes to the Nacrt — cSurvey and Illustrator

The Nacrt has **two drafting routes**, and only one of them is this app's own.
They diverge right after TopoDroid and converge on the same deliverable — a
vector PDF filed in the archive dir — so everything downstream ([5D](#stage-5d)
gathering, [B9](#b9) gating, M6 delivery) is route-blind by construction.

<pre>
                            TopoDroid survey (.tdx)
                                       │
                   ┌───────────────────┴────────────────────┐
                   ▼                                        ▼
  ┌─────────────────────────────────┐   ┌───────────────────────────────────────┐
  │ ROUTE A — cSurvey  (<a href="#stage-3n">3N</a>, ours)   │   │ ROUTE B — Adobe Illustrator           │
  │   .tdx → .csx → cSurvey drawing │   │   .tdx → DXF / PDF export             │
  │   → Nacrt PDF + cave dimensions │   │   → hand-drafted .ai → Nacrt PDF      │
  │   title block: cSurvey's own    │   │   title block: <b>sastavnica</b> (<a href="#stage-4s">4S</a>, <a href="#b13">B13</a>)   │
  └────────────────┬────────────────┘   └───────────────────┬───────────────────┘
                   └─────────────► Nacrt PDF ◄──────────────┘
                 (same artifact, same archive dir, same gates)
</pre>

Route B is **not our intent, and it is not a fork of the pipeline** — it is the
society's established practice: `!!!Digitalizacija` on the Drive is that
workshop, with its own Illustrator manuals (`!Upute_Kukuljan_2020_Adobe
Illustrator.pdf`), its tool file (`!Alati za digitalizaciju.ai`) and the
sastavnica itself, and its `!!!UPUTE.txt` tells a drafter to use them. People
who draft that way will keep drafting that way, and the pipeline serves them at
exactly one point: **[4S](#stage-4s) prefills the sastavnica** so the sixteen
values SB and the zapisnik already hold are not retyped from them by hand.

Everything else in part 2 is shared between the routes — the same SB row, the
same intake leaf, the same OSZ, the same photos, the same gates. Route B needs
no second dossier builder and gets none.

> Picking a part tells you WHAT; the [Bridges section](#bridges--the-scripts-between-the-nodes)
> right below tells you what to RUN — find your part in its per-part table,
> follow the bridge labels through the maps, and each label resolves to its
> command in the [catalog](#bridge-catalog).

## Bridges — the scripts between the nodes

The part map above says what exists; THIS section says **what runs to get from
one node to another**. A *node* is where data lives (SB, a Drive dir, an
external service, a local cache); a *bridge* is the script or human step that
moves data between two nodes. Every scripted bridge is labeled **[B#]** and
every human step **[H#]**; the [catalog below](#bridge-catalog) resolves each
label to its exact command. Deep flags live in the feature README's
[command reference](docs/commands.md#commands) — start from the
bridge, not from the command list.

**Which bridges do I need for part X?**

| Stage | Its bridges |
|---|---|
| [**2B**](#stage-2b) SB master | destination of [**H1**](#h1); source of [B3](#b3)/[B6](#b6)/[B9](#b9); [**B11**](#b11) (M6, `deliver --apply`) writes one row's delivery cells via Excel COM |
| [**2B**](#stage-2b) satellites | [**B1**](#b1) → [**H1**](#h1) |
| [**3N**](#stage-3n) nacrt | [**B10**](#b10) (M5, planned) — until then its own stage's pipeline |
| [**4G**](#stage-4g) geo | [**B4**](#b4) (once per machine); [**B5**](#b5) to check what the finders say |
| [**4I**](#stage-4i) isječak karte | [**B3**](#b3) (standalone; B6 runs it for you) |
| [**4O**](#stage-4o) osz | [**B6**](#b6) (prefill) → [**H2**](#h2) (field) → [**B7**](#b7) (fetch) → [**H1**](#h1); [**B5**](#b5) to verify the finders |
| [**4F**](#stage-4f) fotografije ulaza | [**B8**](#b8) (downsize + rename, done); the *mover* into `!!Fotografije ulaza` is part of [**B11**](#b11) (built 2026-10-22) |
| [**4S**](#stage-4s) sastavnica | [**B13**](#b13) — reads what [**B6**](#b6)/[**B7**](#b7) already know |
| [**5O**](#stage-5o) osobe | [**B12**](#b12) — never writes anything |
| [**5D**](#stage-5d) dosje | [**B9**](#b9) (report); intake tail of M2 pending |

### Map 1 — everything that flows INTO SB

Nothing writes to SB automatically — every inbound edge converges on
[**H1**](#h1), a person pasting a review list into Excel. That is the design,
not a gap ([key facts](#key-facts-that-shape-the-design)). The one tool write is
[**B11**](#b11) `deliver --apply`: one row, the cells delivery owns, after the
archivist confirms (M6, 2026-10-22).

<pre>
  Liburnija LIDAR sheet          filled OSZ zapisnik            empty SB cells a geo
  (satellites, <a href="#stage-2b">2B</a>)               (in the cave's intake dir,     finder could fill
        │                         arrived there via [<a href="#h2">H2</a>])       (found during prefill)
        │ [<a href="#b1">B1</a>] sat sync                │ [<a href="#b7">B7</a>] osz dopune             │ [<a href="#b6">B6</a>] osz prefill
        ▼                              ▼                             ▼
  4 review lists                dopune-sb-iz-osz.csv           dopune-sb.csv
  (new rows · synonyms ·        (pločica · ime→sinonimi ·      (Z · Najbliže mjesto ·
   corrections · decisions)      duljina/dubina · godina ·      Lokalitet)
        │                        autori)                            │
        └───────────────────────────────┴───────────────────────────┘
                                        │
                        [<a href="#h1">H1</a>] a person pastes into Svi objekti
                                        ▼
                     ┌─────────────────────────────────────┐
                     │   SB — Svi objekti  (THE MASTER)    │
                     │   !Speleo_baza_SUE_v3.0.xlsm, Drive │
                     └─────────────────────────────────────┘
</pre>

### Map 2 — producing the field kit (SB → prefilled zapisnik)

The 4O forward direction: from a bare SB row (name, synonym, X/Y) to a
zapisnik a recorder takes to the cave.

<pre>
                  ┌────────────────────────────────────┐
                  │ SB row: ime · sinonimi · X/Y HTRS  │
                  └───────┬─────────────────────┬──────┘
                          │                     │
              [<a href="#b3">B3</a>] karta  │                     │  [<a href="#b6">B6</a>] osz prefill
       (georef.hr, one    │                     │  (runs B3 itself when the
        server-side save) │                     │   excerpt is missing/stale)
                          ▼                     │
                  ┌───────────────┐             │
   georef.hr ───► │ !!Isječci     │────────────►│◄──────── data/geo cache
   (external)     │ karte:        │   excerpt   │          (RGI gazetteer · DGU
                  │ SB_&lt;broj&gt;.png │   embedded  │           granice · DMV tiles)
                  │ !georef_zapisi│             │                ▲
                  └───────────────┘             │                │ [<a href="#b4">B4</a>] geo fetch-data
                                                │                │ (once per machine;
                                                ▼                │  open DGU services)
              ┌──────────────────────────────────────────┐       │
              │ Osnovni speleološki zapisnik/            │   [<a href="#b5">B5</a>] geo locate / kota
              │ SB_&lt;broj&gt;_OSZ.docx  (prefilled: identity,│   (verify the finders
              │ koordinate+izvori, lokacija, kota,       │    against any SB row)
              │ isječak karte)                           │
              └───────────────┬──────────────────────────┘
                              │ [<a href="#h2">H2</a>] recorder completes it in the field and files
                              │      it into the cave's SB_&lt;broj&gt;_… intake dir
                              ▼
              !Za digitalizirat/SB_&lt;broj&gt;_…/   ── from here [<a href="#b7">B7</a>] reads it back (Map 1)
</pre>

### Map 3 — identity, photos, readiness

The bridges that keep names/numbers straight and say when a cave is done.

<pre>
  intake dirs (!Za digitalizirat)  ◄──[<a href="#b2">B2</a>] intake map──── SB row numbers
                                        (SB_&lt;broj&gt;_ prefix proposals, --apply renames)

  staged photos (…za istražit)     ───[<a href="#b8">B8</a>] pull-staged ─► the cave's intake leaf
                                        (MOVES them in, creating the leaf when the
                                         cave has none; drops the SB_&lt;broj&gt;_ prefix)

  a cave's intake leaf             ───[<a href="#b8">B8</a>] process ─────► SB_&lt;broj&gt;_&lt;Ime&gt;_&lt;Autor&gt;_&lt;n&gt;.jpg
                                        (downsized, replacing the originals –
                                         --keep-originals keeps them;
                                         autor from the OSZ. Each run also checks
                                         the queue above and prints the pull-staged
                                         command when this cave still has photos there)

  staged photos (…za istražit)     ◄──[<a href="#b8">B8</a>] check-flag ──► SB
                                        (crosses them against SB's "Fotografija
                                         ulaza" cell; match-queued named the queue
                                         once in 2026-08, and is not run any more)

  everything gathered so far       ───[<a href="#b9">B9</a>] report ──────► the CroSpeleo gate
                                        (per-cave verdict:                (after 6P)
                                         blocker · warning · not-checked-yet)

  registar osoba + izjave dir      ◄──[<a href="#b12">B12</a>] people ─────► SB author cells
  (data/people/registry.json ↔          (list/check: aliases resolved, per-person
   !!Izjave za katastar RH)              izjava linkage, missing-statement audit)

  CroSpeleo objects export (xlsx)  ───[<a href="#b15">B15</a>] societies ───► registar udruga (core/)
                                        (every credited organisation;     read by 4S Istražili
                                         curated overlay on top)           and `societies find`

  SB row + the leaf's filled OSZ   ───[<a href="#b13">B13</a>] sastavnica ──► SB_&lt;broj&gt;_sastavnica.pdf
                                        (the Nacrt title block prefilled            in the leaf
                                         for <a href="#two-routes-to-the-nacrt--csurvey-and-illustrator">route B</a>)

  <a href="#stage-3n">3N</a> survey artifacts              ···[<a href="#b10">B10</a>] (M5, planned)···► dossier (Nacrt + dims)
  finished dossier                 ···[<a href="#b11">B11</a>] (M6, built)·····► SB write-back + archive
                                        delivery; the <a href="#stage-4f">4F</a> mover rides along
</pre>

### Bridge catalog

What each label actually runs. One line here; flags and details in the
[command reference](docs/commands.md#commands).

| Label | Runs | From → to | Run it when |
|---|---|---|---|
| <a name="b1"></a>**B1** | `cavedossier sat sync` | satellite sheet ↔ SB → 4 review lists | the Liburnija sheet changed, or periodically |
| <a name="b2"></a>**B2** | `cavedossier intake map [--apply]` | SB numbering → intake dir names | new field-material folders appeared |
| <a name="b3"></a>**B3** | `cavedossier karta <broj>` | SB row → georef.hr → `!!Isječci karte` | a cave needs its excerpt (B6 calls this for you); each run is a server-side save |
| <a name="b4"></a>**B4** | `cavedossier geo fetch-data` | open DGU services → `data/geo`, including the DMV tiles under every SB cave since 2026-12-01 (`--no-dem` skips) | once per machine (and after deleting the cache) |
| <a name="b5"></a>**B5** | `cavedossier geo locate/kota <broj>` · `geo map <broj>` (2026-12-01) | `data/geo` + RGI ↔ one SB row; `map` → `runs/geo/SB_<broj>/map.json` + `hillshade.png` for the dashboard's 4G map, where the operator's Lokalitet choice is saved as `lokalitet-objekt.json` in the cave's leaf (read by [B6](#b6)) | verifying what the finders would say — feeds nothing; `map` feeds only the dashboard |
| <a name="b6"></a>**B6** | `cavedossier osz prefill <broj>` | SB + excerpt + geo + the nacrt's `_dimenzije.json` (Duljina/Dubina since 2026-10-02; Broj/Širina/Visina ulaza since 2026-10-03, project 0005) → prefilled DOCX (+ `dopune-sb.csv`) | a queued cave is about to be explored, or an explored one needs its zapisnik started |
| <a name="b7"></a>**B7** | `cavedossier osz dopune <broj>` (was `osz backfill` until 2026-10-04) | filled zapisnik → `dopune-sb-iz-osz.csv`; its read-only sibling `cavedossier osz provjera <broj>` (2026-10-04) reads the same zapisnik and lists the obligatory fields still empty, no artifact | a completed zapisnik landed in the cave's intake dir; `provjera` before 3N KORAK 3c |
| <a name="b8"></a>**B8** | `cavedossier photos process` (per cave) · `photos pull-staged` (queue → intake leaf) · `photos check-flag` · `photos match-queued` (one-off staging sweep, finished) | intake photos → archive-ready copies; staged photos ↔ SB | a cave's field photos arrived in its intake leaf |
| <a name="b9"></a>**B9** | `cavedossier report --cave <x>` | gathered sources → gate verdicts | any time — it never changes anything |
| <a name="b10"></a>**B10** | *(M5, planned)* | 3N Nacrt + dimensions → dossier | — |
| <a name="b12"></a>**B12** | `cavedossier osz backfill <broj>` (3N KORAK 4) | `<ime>_dimenzije.json` → the measured cells of the existing OSZ (Duljina/Dubina/…, Broj/Širina/Visina ulaza) | right after KORAK 3b; the dashboard's 3N page and the kit's `csurvey_4_upisi_osz.bat` |
| <a name="b11"></a>**B11** | *(M6)* `cavedossier deliver <broj> [--apply --katastarski-broj N]` — the dashboard's 6P page | dossier → the archivist's review → katastarski broj stamped into the Nacrt + OSZ + SB, Nacrt/OSZ/photos filed under it, the leaf moved to `Arhiva` | the SUE gate passes (6P `gate.py` SB fields + `osz provjera` + files; no izjava) and the archivist confirms; [6P README](stages/6P-predaja/README.md), design in [m6-delivery-design.md](stages/6P-predaja/docs/m6-delivery-design.md). Built 2026-10-22, rehearsed on a SB copy, not yet run live |
| <a name="b12"></a>**B12** | `cavedossier people list/check` | people registry ↔ izjave dir ↔ SB author cells → audit + `statements-index.json` | a new izjava or author appeared, or periodically — it never changes anything |
| <a name="b13"></a>**B13** | `cavedossier sastavnica <broj>` | SB + the leaf's filled OSZ + geo → `SB_<padded>_sastavnica.pdf` in the cave's intake leaf | a cave is about to be drafted in Illustrator ([route B](#two-routes-to-the-nacrt--csurvey-and-illustrator)); best after the zapisnik is filled, but useful before it |
| <a name="b14"></a>**B14** | `cavedossier nacrt <broj>` · `cavedossier gost nacrt <folder>` (2026-11-25) | KORAK 3's printed plan + profile + dimensions → `SB_<padded>_nacrt.pdf` in the cave's intake leaf; the `gost` twin takes a local guest project instead (title block typed by hand in `podaci.json`, no SB / Drive / OSZ) → `<Ime>_nacrt.pdf` in that folder | a cave's sketch has been corrected and printed ([route A](#two-routes-to-the-nacrt--csurvey-and-illustrator)); it composes both drawings onto the 4S title block at true scale. `gost`: a survey that is not in SB, e.g. another club's — the dashboard's **Gost** page ([4S](stages/4S-sastavnica/README.md#cavedossier-gost--the-nacrt-for-a-survey-that-is-not-in-sb)) |
| <a name="b15"></a>**B15** | `cavedossier societies build` (+ `find`/`list`/`check`, read-only) | CroSpeleo objects export → `core/crospeleo_organizations.json` (the registar udruga's ground truth) | a fresh CroSpeleo export was downloaded, or a society is missing from `societies find` |
| <a name="h1"></a>**H1** | a person, in Excel | any `dopune-*.csv` / review list → `Svi objekti` | after B1 / B6 / B7 produce one |
| <a name="h2"></a>**H2** | the recorder, in the field | prefilled DOCX → completed zapisnik → cave's intake dir | after B6, around the exploration |

### Chains — whole journeys, bridge by bridge

The map answers "how do I get from A to B" as a bridge sequence:

- **A LIDAR point becomes an SB cave:** Liburnija sheet → [**B1**](#b1) →
  [**H1**](#h1) → SB row (*Za istražit*).
- **Prepare the field kit for a queued cave:** [**B4**](#b4) (first time only) →
  [**B6**](#b6) (auto-runs [**B3**](#b3) if needed) → print/hand over →
  [**H2**](#h2).
- **After the exploration:** [**H2**](#h2) (zapisnik filed) → [**B7**](#b7) →
  [**H1**](#h1) (SB backfilled) → [**B8**](#b8) (photos) → [**B9**](#b9)
  (is CroSpeleo met?) — while [B11](#b11) `deliver` is the SUE gate: the archivist reviews, one click delivers and writes back.
- **Draft a cave in Illustrator ([route B](#two-routes-to-the-nacrt--csurvey-and-illustrator)):**
  TopoDroid DXF/PDF export → the drafter's `.ai` → [**B13**](#b13) puts
  `SB_<broj>_sastavnica.pdf` in the same intake leaf → the drafter places it →
  Nacrt PDF, which rejoins every other chain unchanged.
- **Just checking where a cave stands:** [**B9**](#b9) alone; to sanity-check
  the finders' data first, [**B5**](#b5).
- **A new author (or izjava) appears:** file `Izjava_<Ime>.<ext>` into
  `!!Izjave za katastar RH` → [**B12**](#b12) (`people check` links it, or names
  the registry entry to add) → [**B9**](#b9) re-checks any cave they authored.

## Key facts that shape the design

- **SB is an Excel workbook**, `!Speleo_baza_SUE_v3.0.xlsm` — live, macro-heavy, shared,
  on a Google Drive Desktop mount. No Google API anywhere: all cloud access is
  locally-synced paths (`LOCAL_DRIVE_ROOT`). Reads are openpyxl (save physically
  impossible); the only safe write path is xlwings/Excel COM (Excel itself saves).
  See `stages/0P-platform/docs/EXCEL_WORKBOOK_SAFETY.md`.
- **Gating discipline** (inherited from crospeleo-automation): two tiers — *warnings*
  (advisory) vs *blockers* (hard gate on the final action). Statements ("Izjava za
  katastar") are checked **per author**, drawing and photo authors separately;
  statements live in their own Drive dir. Since 2026-08-30 the check goes through
  the **registar osoba** (`data/people/registry.json`): one
  canonical name per person with aliases derived automatically, so SB's
  `L.Kukuljan`, an OSZ's `Lovel Kukuljan` and `Izjava_LKukuljan.pdf` are one
  person, and a locality-scoped izjava no longer satisfies a cave elsewhere. A
  missing/wrong-scope author izjava blocks **CroSpeleo** (never the SUE
  number — user, 2026-10-22); any other named person (recorder, team) without
  an izjava — or absent from the registry — warns.
- **Two gates, in two stages** (user, 2026-08-26; split 2026-10-22). The
  society's own step — Nacrt + OSZ + fotografije ulaza + pločica, **no izjava** —
  earns the cave its **katastarski broj SUE**, which moves its SB row into
  *Istraženi*; it is [6P](#stage-6p)'s last gate, the archivist's review. The
  stricter CroSpeleo bar (Protokol v6, izjave of every author included) is
  [5D](#stage-5d)'s, and comes after: it needs the SUE number. A cave's SB lifecycle is therefore
  *Za istražit* → *Nesređeni* → *Istraženi*, and everything short of Istraženi is
  a queue item.
- **Croatian terms are domain identity** (OSZ, Nacrt, SB, SUE, izjava, isječak karte) —
  see [shared/glossary.md](shared/glossary.md). The codebase itself is English.
- **Never join a satellite on its own row number** (2B). Every satellite
  numbers its own rows, and those numbers leak into folder and file names where
  three schemes collide; a measured test resolved 5 of 20 field numbers to the
  *wrong* cave. Join on a shared key, ranked: Broj pločice → `LiDAR Kristal N`
  synonym → Katastarski broj RH → HTRS coordinates (tight, calibrated bands) →
  name (corroboration and duplicate-guard only). Details and the measurements:
  [sb-satellite-tables.md](stages/2B-baza/docs/sb-satellite-tables.md).
- **A LIDAR table carries a stage SB does not model**: *probable* caves — points
  nobody has yet checked are caves at all (`provjereno` / `speleo_obj`). A row
  crosses into SB only once it is confirmed a cave, entering as *Za istražit* or
  *Istraženi*; SB gets no "za provjeriti" sheet for now. So the satellite owns
  the pre-SB stage and SB owns everything after the crossing — that split is what
  makes the traffic safely two-way.
- **Nothing writes to a live shared source automatically.** SB is a macro-heavy
  workbook and Liburnija is a Google Sheet people type into in the field, so
  `sat sync` produces review lists (a paste-able CSV for SB, worksheets for the
  rest) and a person carries them out. Same reasoning as the Excel safety rules:
  [sb-liburnija-hub.md](stages/2B-baza/docs/sb-liburnija-hub.md) §7.
- **Real data from day one**: development and testing run against real dirs (photos,
  csx, descriptions) under gitignored `example/` zones; committed test fixtures are
  tiny and synthetic.
- **Reuse by porting**: code is COPIED from read-only `../crospeleo-automation` and
  adapted; every copy is logged in `stages/0P-platform/docs/PORTING.md`.

## Dev vs prod — a duality to design for (first slice shipped 2026-09-02)

Today everything runs in **dev**: this repo on the developer's PC (VS Code,
local Python venvs, a Google Drive Desktop mount, GitHub as backup). But
**prod is the registry Drive itself** — the shared `Speleo baza SUE` folder is
where the society's real work lives, and the people who will eventually run
these tools (recorders, the archivist) work *there*, not in a cloned repo.
Anything a tool needs must therefore one day be available FROM the Drive side:
not just entry-point scripts, but everything they stand on —

- the Python package + its optional extras (or a packaged/self-contained form);
- per-machine config (`.env`: `LOCAL_DRIVE_ROOT`, georef credentials) with a
  setup story a non-developer can follow;
- the regenerable local data (`data/geo/` GeoPackages + DEM tiles — or cloud
  copies of them on the Drive so `fetch-data` becomes a copy, not a download);
- the committed inputs tools read at runtime (OSZ v10 template,
  `config/selectors.yaml`, `config.yaml`).

**The first prod slice shipped 2026-09-02** and gained its third command
2026-09-19: `osz prefill`, `photos process` and `sastavnica` run from
versioned, double-clickable launchers in the dedicated Drive folder
`!!!Digitalizacija/SurveyScraper5/` (launchers, the `v<X>/`
bundle, the `podaci/geo/` cloud copy, `_arhiva/`). First run installs locally to
`%LOCALAPPDATA%\CaveDossier\v<X>` (guided system-Python setup, venv + pip,
geo copy, `.env` with `LOCAL_DRIVE_ROOT` derived from the launcher's own
location); everything on the Drive is generated by
`prod/build_prod.py --version X.Y --publish` — see
the feature README §[Prod launchers on the
Drive](docs/commands.md#prod-launchers-on-the-drive) and the
decision record. Since v1.2 (same day) operator machines also run the
`[karta]` georef.hr flow themselves — prefill collects a missing excerpt on
the spot; every run writes a log under `%LOCALAPPDATA%\CaveDossier\logs\`
for remote debugging. **v1.4 (2026-09-19)** added the
[4S](#stage-4s) `sastavnica` launcher — the first one aimed at the
[Illustrator route](#two-routes-to-the-nacrt--csurvey-and-illustrator)'s
drafters rather than at recorders.

**v2.0 (published 2026-10-23) collapses all of that into one
launcher.** `SurveyScraper5.bat` installs as before, then starts the 0P
dashboard (`cavedossier gui`) with no window, or reuses the running one, and
opens it in the browser. Every per-command launcher and the whole `csurvey_*`
kit retire into `_arhiva/`. The 3N tools ship inside the bundle as
`csx-alati/`, so prod has no Drive-side tool folder left. See
[prod/README.md](prod/README.md#the-dashboard-launcher--for-everyone) and
[the decision](docs/design-decisions.md#the-dashboard-on-the-drive-one-launcher-every-bat-retired-2026-10-22).

The standing portability rules remain in force for every new tool — they are
what made the slice cheap:

- **One command per tool, no repo knowledge required to run it** — every
  capability is a `cavedossier` subcommand with the Redni broj as the only
  input; keep it that way.
- **Per-machine facts live only in `.env`**, never in code or committed config.
- **Every local dataset must be regenerable from open services by one command**
  (`geo fetch-data` is the model) — a prod machine can then be provisioned
  by running it once, or by copying a ready-made bundle to/from the Drive.
- **Outputs already land in prod** (the `!!`-prefixed Drive dirs) and tolerate
  hand management there — that contract (fail-soft delivery, self-healing
  collections, review lists instead of writes) is the prod interface and must
  survive any packaging.

What the 2026-09-02 slice delivered of the anticipated shape: the thin
launcher scripts beside the Drive dirs, the cloud copy of `data/geo/`, the
template + config riding in the bundle, and the operator setup guide
(`PROCITAJ_ME.txt`, generated). Still open, tracked in the feature backlog:
a fully bundled runtime (no Python install step), prod coverage for further
commands as they stabilize, and update notification beyond "a newer launcher
appeared in the folder".

## Milestones (stage 2)

The **canonical definition** of the M-numbers used across STATUS, SESSIONS and
the code comments. They are the build order of stage 2 (the stationary app),
roughly M0 → M6; M3/M4 were explicitly order-flexible. Current per-milestone
state lives in [STATUS.md](STATUS.md) — this table only says what each one IS.

| M | Name | What it delivers | Parts |
|---|---|---|---|
| **M0** | Docs scaffold | Feature skeleton: pyproject, config, docs, sessions/backlog discipline | — |
| **M1** | SB read-only | `SBReader` against the live workbook (sandbox → live), `sb columns/inspect/stats`, the mode banner | 2B |
| **M2** | Dossier skeleton + `report` | The `CaveDossier` object, two-gate rule table, lifecycle states, `report --cave`; archive **intake** (resolving a cave's files on Drive) is the tail that closes it | 5D |
| **M3** | Isječak karte | The georef.hr flow ported: `karta <broj>` → excerpt PNG + georef zapis delivered to `!!Isječci karte` | 4I |
| **M4** | OSZ builder | Both directions over the v10 template: **prefill** (SB + geo finders → `SB_<broj>_OSZ.docx`) and **backfill** (filled zapisnik → SB backfill review list); the CroSpeleo-field reader (checkbox groups, narratives, Docs variant) is its tail | 4O |
| **M5** | 3N artifact handoff | Consume the survey pipeline's products (Nacrt PDF + dimensions) into the dossier — integration via files, never imports | 3N↔5D |
| **M6** | SB write-back + delivery | The only WRITE milestone: xlwings/COM write-back of gathered data into SB, delivery of finished dossiers into the archive dirs; the [4F](#stage-4f) **mover** rides along — downsizing and the `SB_<broj>_…` naming are done (2026-09-01), but the move into `!!Fotografije ulaza` under the katastarski broj can only happen once that number exists. **Built 2026-10-22** as `deliver` ([6P](#stage-6p)) — not yet run against the live SB | 2B, 4F, 6P |
