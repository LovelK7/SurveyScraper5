"""Part 2.1b orchestrator: SB row → maximally prefilled OSZ DOCX.

``cavedossier osz prefill <Redni broj>``:

1. resolve the SB row (the Redni broj is the only input, as with ``karta``);
2. ensure the isječak karte exists — reuse the delivered ``SB_<broj>.png``
   when it is current, otherwise run the 2.1c georef flow (worker functions
   directly, never the CLI); a karta failure degrades to an empty frame;
3. run the locality + elevation finders (both fail-soft);
4. resolve every field under the precedence rule (user, 2026-08-30):
   **SB wins** — a computed value only fills an empty cell, a disagreement
   is a printed warning, never an override;
4a. take Duljina / Horizontalna duljina / Dubina / Visinska razlika from the
   newest 3N ``<name>_dimenzije.json`` in the cave's intake leaf, when there
   is one (user, 2026-10-02) — measured facts, so they outrank a value an
   older OSZ recorded; SB's Duljina/Dubina still never fill the zapisnik;
5. fill the v10 template, embed the PNG, deliver
   ``SB_<padded>_OSZ.docx`` into ``archive.osz_prefill_dir`` and keep run
   artifacts (DOCX copy, prefill.json, dopune-sb.csv) under
   ``runs/osz/<padded>/``.

The dopune-sb.csv review list is the ONLY route by which computed values
reach SB: a person pastes them (never-auto-write rule, ARCHITECTURE.md).
Nothing here marks dossier ``Source.OSZ`` gathered — that provenance means
"read back out of a FILLED zapisnik", and this tool writes a blank one.
"""

from __future__ import annotations

import csv
import json
import math
import re
import shutil
import zipfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from cave_dossier import georef
from cave_dossier.core.config import Settings
from cave_dossier.core.matching import SB_PREFIX
from cave_dossier.core.normalization import normalize_lookup_key, parse_optional_float
from cave_dossier.core.paths import workspace
from cave_dossier.geo import elevation as elevation_mod
from cave_dossier.geo import locality as locality_mod
from cave_dossier.geo.locality_choice import read_choice
from cave_dossier.intake.scanner import find_cave_leaf
from cave_dossier.osz import pristupi
from cave_dossier.osz.addresses import KARTA_FRAME, TEMPLATE_VERSION, V10
from cave_dossier.osz.models import FieldValue, PrefillResult, SBUpdate
from cave_dossier.osz.writer import OszDocument
from cave_dossier.sb.loader import CaveRow, SBReader

# Package asset: travels with this subpackage, so it resolves the same under
# an editable install, a wheel and the extracted prod bundle.
TEMPLATE_PATH = Path(__file__).resolve().parent / "templates" / "Zapisnik_OSZ_v10.docx"
RUNS_DIR = workspace("runs", "osz")

SB_UPDATES_CSV_COLUMNS = ("Redni broj", "Stupac", "Vrijednost", "Izvor", "Napomena")

# The LiDAR flag (user, 2026-08-30): a cave whose name or synonym carries
# "lidar" (which also covers "lidarka" and the "LiDAR Kristal N" convention
# every Liburnija-derived row gets) had its coordinates AND Z produced by
# the LiDAR analysis — so Izvor koordinata and Izvor kote ulaza are known in
# advance. "LiDAR" normalises to the CroSpeleo vocabulary's "LIDAR" option
# (osz_parser matches on normalize_lookup_key), so the friendly casing is
# downstream-safe.
LIDAR_SOURCE_LABEL = "LiDAR"
_LIDAR_KEY = "lidar"


class PrefillError(RuntimeError):
    """Hard failure — no document could be produced; message is CLI-ready."""


@dataclass(frozen=True)
class PrefillOutcome:
    result: PrefillResult
    docx_path: Path            # the run-dir copy (always exists on success)
    delivered_path: Path | None  # the Drive copy, when a dir is configured
    sidecar_path: Path
    sb_updates_path: Path | None


def run_prefill(
    settings: Settings,
    serial: int,
    *,
    debug: bool = False,
    force_karta: bool = False,
    offline: bool = False,
) -> PrefillOutcome:
    if not TEMPLATE_PATH.exists():
        raise PrefillError(f"OSZ template not found: {TEMPLATE_PATH}")

    reader = SBReader(settings)
    cave = georef.find_by_serial(reader, settings, serial)
    if cave is None:
        raise PrefillError(f"No SB row carries Redni broj {serial}.")

    result = PrefillResult(
        serial=serial,
        cave_name=cave.object_name or "",
        sue_number=cave.sue_number or None,
        template_version=TEMPLATE_VERSION,
    )

    x_htrs = _sb_float(cave, settings.sb_x_htrs_column)
    y_htrs = _sb_float(cave, settings.sb_y_htrs_column)

    # The cave's intake leaf, resolved first: a zapisnik open in Word there
    # is worth a warning BEFORE the slow karta/finder work, not after it.
    intake_folder = _existing_intake_folder(settings, serial)
    if intake_folder is not None:
        lock = _word_lock(intake_folder / f"{_sb_prefix(serial)}_OSZ.docx")
        if lock is not None:
            print(f"⚠ {_LOCKED_NOTE} ({lock.name}) – dokument će ostati samo lokalno.")

    png_bytes = _ensure_karta(settings, cave, serial, result,
                              debug=debug, force=force_karta, offline=offline,
                              has_coords=x_htrs is not None and y_htrs is not None)

    finding = None
    kota_finding = None
    if x_htrs is not None and y_htrs is not None:
        finding = locality_mod.build_finder(settings, offline=offline).locate(
            x_htrs,
            y_htrs,
            sb_lokalitet=_sb_text(cave, _field_column(settings, "locality")),
            sb_najblize_mjesto=_sb_text(cave, _field_column(settings, "nearest_place")),
        )
        result.notes.extend(finding.notes)
        kota_finding = elevation_mod.build_finder(settings, offline=offline).kota(x_htrs, y_htrs)
        result.notes.extend(kota_finding.notes)
    else:
        result.notes.append(
            "SB red nema upotrebljive X/Y HTRS koordinate – lokacija, kota i karta preskočeni."
        )

    # The operator's Lokalitet choice from the 4G map (D1, user 2026-12-01):
    # lokalitet-objekt.json in the cave's leaf outranks SB and the finder.
    choice = read_choice(intake_folder, result.notes) if intake_folder is not None else None
    _resolve_fields(settings, cave, result, x_htrs, y_htrs, finding, kota_finding, choice)

    run_dir = RUNS_DIR / georef.padded_serial(serial)
    run_dir.mkdir(parents=True, exist_ok=True)

    # Migration (user, 2026-08-30): an OSZ already in the cave's intake
    # leaf — an older prefill someone filled in, or a hand-made zapisnik in
    # the v10 layout — carries content forward into the fresh document; the
    # old file survives as a _stari backup for comparison. The survey's
    # measured dimensions go in BEFORE the migration so they hold their
    # ground against the old document's recorded numbers.
    _resolve_dimensions(intake_folder, result)
    old_osz_path = _find_old_osz(intake_folder, result) if intake_folder else None
    old_content = None
    if old_osz_path is not None:
        old_content = _migrate_old_osz(old_osz_path, result, run_dir)

    docx_name = f"{_sb_prefix(serial)}_OSZ.docx"
    docx_path = run_dir / docx_name
    _write_docx(docx_path, result, png_bytes, serial)

    unchanged = (_content_unchanged(old_content, result)
                 and not _karta_newly_embedded(old_osz_path, png_bytes))
    delivered_path = _deliver(settings, cave, serial, docx_path, docx_name, result,
                              intake_folder=intake_folder,
                              old_osz_path=old_osz_path,
                              unchanged=unchanged)

    sidecar_path = run_dir / "prefill.json"
    sidecar_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")

    sb_updates_path = None
    if result.sb_updates:
        sb_updates_path = run_dir / "dopune-sb.csv"
        write_sb_updates(sb_updates_path, serial, result.sb_updates)

    return PrefillOutcome(
        result=result,
        docx_path=docx_path,
        delivered_path=delivered_path,
        sidecar_path=sidecar_path,
        sb_updates_path=sb_updates_path,
    )


# ── karta ────────────────────────────────────────────────────────────
def _ensure_karta(
    settings: Settings,
    cave: CaveRow,
    serial: int,
    result: PrefillResult,
    *,
    debug: bool,
    force: bool,
    offline: bool,
    has_coords: bool,
) -> bytes | None:
    paths = georef.delivery_paths(settings, serial)
    if paths is None:
        result.notes.append(
            "Nije konfiguriran archive.map_excerpts_dir / LOCAL_DRIVE_ROOT – "
            "isječak karte preskočen."
        )
        return None

    if paths.png.exists() and not force:
        reason = georef.refresh_reason(settings, serial, cave.object_name or "")
        if reason is None:
            result.karta_status = "reused"
            return paths.png.read_bytes()
        if offline:
            # Can't refresh without georef.hr — the stale excerpt is still
            # better than an empty frame; the note says why.
            result.notes.append(
                f"offline način: isječak karte je zastario ({reason}) – "
                "ugrađen postojeći, osvježi kad bude mreže."
            )
            result.karta_status = "reused"
            return paths.png.read_bytes()
        result.notes.append(f"Isječak karte je zastario ({reason}) – dohvaćam ponovno.")

    if offline:
        if paths.png.exists():  # --force-karta while offline: keep what exists
            result.notes.append(
                "offline način: --force-karta zanemaren, ugrađen postojeći isječak."
            )
            result.karta_status = "reused"
            return paths.png.read_bytes()
        result.notes.append(
            "offline način: isječak karte nije prikupljen, georef.hr tijek preskočen."
        )
        return None

    if not has_coords:
        return None

    try:
        import playwright  # noqa: F401 — probe: is the [karta] extra installed?
    except ImportError:
        # Prod machines deliberately ship without [karta] (no browser, no shared
        # georef.hr credentials) — collection stays a dev step, so the note must
        # name that step, not leak a Python import error.
        result.notes.append(
            "Isječak karte za ovaj objekt još nije prikupljen, a prikupljanje "
            "nije dostupno na ovom računalu – javi razvijatelju da pokrene "
            f"`cavedossier karta {serial}`, pa ponovi prefill."
        )
        return None

    print("Isječak karte nedostaje – pokrećem georef.hr tijek (2.1c) …")
    try:
        georef_input = georef.build_input(cave, settings)
        flow_result = georef.run_for_cave(settings, georef_input, debug=debug)
    except Exception as exc:  # noqa: BLE001 — karta failure must not kill the prefill
        result.notes.append(f"Georef tijek se srušio: {exc} – okvir karte ostaje prazan.")
        return None
    if not flow_result.success:
        message = flow_result.error_message or str(flow_result.georef_status)
        result.notes.append(f"Georef tijek NIJE uspio ({message}) – okvir karte ostaje prazan.")
        result.notes.extend(f"georef: {w}" for w in flow_result.warnings)
        return None
    delivered = georef.deliver(settings, cave.object_name or "", serial, flow_result)
    result.karta_status = "fetched"
    return delivered.png.read_bytes()


# ── field resolution (SB wins) ───────────────────────────────────────
def _resolve_fields(
    settings: Settings,
    cave: CaveRow,
    result: PrefillResult,
    x_htrs: float | None,
    y_htrs: float | None,
    finding,
    kota_finding,
    choice=None,
) -> None:
    fields = result.fields

    # Deliberately NOT filled from SB (user, 2026-08-30): Katastarski broj —
    # the archivist assigns it manually at the very end, never a prefill;
    # Duljina/Dubina — supplied by the survey process (2.1a, now 3N), not SB;
    # Datum istraživanja — SB only holds a year, the real date comes from
    # the field data. Amended 2026-10-02: the survey process now exists, so
    # the measured dimensions come from the 3N dimensions file in
    # `_resolve_dimensions` — still never from SB.
    plaque = _sb_text(cave, settings.sb_plaque_column)
    if plaque:
        fields["broj_plocice"] = FieldValue(value=plaque, source="sb")
    if cave.object_name:
        fields["ime_objekta"] = FieldValue(value=cave.object_name, source="sb")
    synonyms = _sb_text(cave, _field_column(settings, "synonyms"))
    if synonyms:
        fields["sinonimi"] = FieldValue(value=synonyms, source="sb")

    # Integer metres: SB carries them that way and the georef form demands it.
    if x_htrs is not None:
        fields["x_htrs"] = FieldValue(value=str(int(round(x_htrs))), source="sb")
    if y_htrs is not None:
        fields["y_htrs"] = FieldValue(value=str(int(round(y_htrs))), source="sb")

    # Izvor koordinata (user, 2026-08-30): LiDAR-derived caves are known in
    # advance; everything else defaults to GPS — the most common source by
    # far. Both spellings are exact CroSpeleo vocabulary matches.
    lidar = _is_lidar_derived(cave, settings)
    if x_htrs is not None or y_htrs is not None:
        if lidar:
            fields["izvor_koordinata"] = FieldValue(value=LIDAR_SOURCE_LABEL, source="lidar-flag")
        else:
            fields["izvor_koordinata"] = FieldValue(value="GPS", source="default")

    if finding is not None:
        if finding.zupanija:
            fields["zupanija"] = FieldValue(value=finding.zupanija, source="geo-admin")
        if finding.grad_opcina:
            fields["grad_opcina"] = FieldValue(value=finding.grad_opcina, source="geo-admin")
        if finding.najblize_mjesto:
            fields["najblize_mjesto"] = FieldValue(
                value=finding.najblize_mjesto, source=finding.najblize_mjesto_source
            )
            if finding.najblize_mjesto_source == "geo-admin":
                # Geo-admin wins this field outright (user, 2026-09-01):
                # an empty SB cell gets a fill proposal, a DIFFERING one a
                # correction proposal — both via the review CSV, never
                # written automatically.
                sb_current = _sb_text(cave, _field_column(settings, "nearest_place"))
                if not sb_current:
                    result.sb_updates.append(SBUpdate(
                        column=_field_column(settings, "nearest_place") or "Najbliže mjesto",
                        value=finding.najblize_mjesto,
                        source="DGU naselja (točka ulaza)",
                    ))
                elif normalize_lookup_key(sb_current) != normalize_lookup_key(finding.najblize_mjesto):
                    result.sb_updates.append(SBUpdate(
                        column=_field_column(settings, "nearest_place") or "Najbliže mjesto",
                        value=finding.najblize_mjesto,
                        source="DGU naselja (točka ulaza)",
                        note=f"ispravak – SB kaže '{sb_current}'",
                    ))
        if finding.lokalitet:
            fields["lokalitet"] = FieldValue(
                value=finding.lokalitet, source=finding.lokalitet_source
            )
            if finding.lokalitet_source == "geo-rgi":
                result.sb_updates.append(SBUpdate(
                    column=_field_column(settings, "locality") or "Lokalitet",
                    value=finding.lokalitet,
                    source="RGI (najbliži toponim)",
                ))

    if choice is not None:
        _apply_locality_choice(settings, cave, result, choice, x_htrs, y_htrs)

    _resolve_kota(settings, cave, result, kota_finding, lidar)
    _resolve_pristup(result)


LOCALITY_CHOICE_SOURCE = "izbor na karti (4G)"


def _apply_locality_choice(settings: Settings, cave: CaveRow, result: PrefillResult,
                           choice, x_htrs: float | None, y_htrs: float | None) -> None:
    """Lokalitet = the operator's map choice (source ``operator``): it beats
    SB and the RGI pick (D1), already ordered small -> regional (D3). SB is
    never written: a differing SB value gets a correction row in
    dopune-sb.csv instead of the finder's proposal."""
    column = _field_column(settings, "locality") or "Lokalitet"
    result.fields["lokalitet"] = FieldValue(value=choice.text, source="operator",
                                            note=LOCALITY_CHOICE_SOURCE)
    if x_htrs is not None and y_htrs is not None and choice.moved_from(x_htrs, y_htrs):
        result.notes.append("Izbor lokaliteta napravljen je za drugu točku ulaza "
                            "– provjeri ga na karti (4G).")
    result.sb_updates = [u for u in result.sb_updates if u.column != column]
    sb_value = _sb_text(cave, column)
    if not sb_value:
        result.sb_updates.append(SBUpdate(column=column, value=choice.text,
                                          source=LOCALITY_CHOICE_SOURCE))
    elif normalize_lookup_key(sb_value) != normalize_lookup_key(choice.text):
        result.sb_updates.append(SBUpdate(column=column, value=choice.text,
                                          source=LOCALITY_CHOICE_SOURCE,
                                          note=f"ispravak – SB kaže '{sb_value}'"))


def _resolve_pristup(result: PrefillResult) -> None:
    """Shared approach text when a config/pristupi.yaml rule matches the
    RESOLVED Najbliže mjesto + Lokalitet (post-precedence, so an SB value
    and a finder-filled one behave the same)."""
    najblize = result.fields.get("najblize_mjesto")
    lokalitet = result.fields.get("lokalitet")
    text = pristupi.find_pristup(
        najblize.value if najblize else None,
        lokalitet.value if lokalitet else None,
    )
    if text:
        result.fields["polozaj_pristup"] = FieldValue(value=text, source="pristup-template")


def _is_lidar_derived(cave: CaveRow, settings: Settings) -> bool:
    """True when the cave's name or a synonym carries the LiDAR marker."""
    synonyms = SBReader._cell_as_text(
        cave.values, settings.sb_field_columns.get("synonyms", "Sinonimi")
    )
    for text in (cave.object_name, synonyms):
        if text and _LIDAR_KEY in normalize_lookup_key(text):
            return True
    return False


def _resolve_kota(settings: Settings, cave: CaveRow, result: PrefillResult,
                  kota_finding, lidar: bool) -> None:
    # The OSZ states the kota in whole metres (user, 2026-10-21, SB 0357:
    # "671,149" → "671"); a sub-metre Z is false precision for an entrance.
    sb_z = _round_kota(_sb_float(cave, _field_column(settings, "entrance_elevation_m")))
    computed = _round_kota(kota_finding.elevation_m if kota_finding is not None else None)

    label = settings.geo_elevation_source_label

    if sb_z is not None:
        result.fields["kota_ulaza"] = FieldValue(value=_format_number(sb_z), source="sb")
        if lidar:
            # A LiDAR cave's SB Z came from the LiDAR analysis, whatever
            # the DMV grid says — the source is known in advance. A grid
            # disagreement is still worth a heads-up, but stays advisory.
            result.fields["izvor_kote"] = FieldValue(
                value=LIDAR_SOURCE_LABEL, source="lidar-flag"
            )
            if computed is not None and abs(computed - sb_z) > settings.geo_elevation_tolerance_m:
                result.mismatches.append(
                    f"Kota ulaza: SB (LiDAR) kaže {_format_number(sb_z)} m, "
                    f"{label} kaže {_format_number(computed)} m "
                    f"(razlika > {_format_number(settings.geo_elevation_tolerance_m)} m). "
                    "SB vrijednost je zadržana, Izvor kote je LiDAR."
                )
            return
        if computed is not None and abs(computed - sb_z) > settings.geo_elevation_tolerance_m:
            # Disagreement: SB's value stands, and a hand-entered Z that
            # contradicts the DMV grid most likely came off a GPS device —
            # default the source to GPS (user, 2026-09-01, SB 1255) and warn.
            # source="default" keeps it overridable by a recorded old-OSZ value.
            result.fields["izvor_kote"] = FieldValue(value="GPS", source="default")
            result.mismatches.append(
                f"Kota ulaza: SB kaže {_format_number(sb_z)} m, "
                f"{label} kaže {_format_number(computed)} m "
                f"(razlika > {_format_number(settings.geo_elevation_tolerance_m)} m). "
                "SB vrijednost je zadržana, Izvor kote pretpostavljen kao GPS."
            )
            return
        # The society's Z values are DMV/LiDAR-derived (user, 2026-08-30) —
        # Izvor kote gets the label whenever the kota goes in.
        result.fields["izvor_kote"] = FieldValue(value=label, source="sb")
        return

    if computed is not None:
        result.fields["kota_ulaza"] = FieldValue(
            value=_format_number(computed), source="dmv-dgu"
        )
        result.fields["izvor_kote"] = FieldValue(value=label, source="dmv-dgu")
        result.sb_updates.append(SBUpdate(
            column=_field_column(settings, "entrance_elevation_m") or "Z",
            value=_format_number(computed),
            source=label,
            note=kota_finding.tile_name or "",
        ))


# ── the survey's measured dimensions (3N) ────────────────────────────
#: OSZ field → how to pull it out of ``<name>_dimenzije.json``.
DIMENSION_FIELDS = ("duljina", "horizontalna_duljina", "dubina", "visinska_razlika")
DIMENSION_SOURCE = "nacrt"
#: The entrance cells the same file answers (project 0005, user 2026-10-03).
ENTRANCE_FIELDS = ("sirina_ulaza", "visina_duljina_ulaza", "broj_ulaza")
# Which *Vrsta objekta* ticks say what the ENTRANCE is: a hole in the ground
# (the pit reading: the two plan extents, small × large) or an opening in a
# slope (the horizontal reading: width in the plan × height in the profile).
# "Jama sa špiljskim ulazom" is a pit entered through a cave-like opening,
# "špilja s jamskim ulazom" a cave entered through a hole. SB has no type
# column, so the zapisnik's own ticks decide; geometry only guesses.
_PIT_ENTRANCE_TICKS = ("jama", "špilja s jamskim ulazom", "jamski sustav")
_HORIZONTAL_ENTRANCE_TICKS = ("špilja", "jama sa špiljskim ulazom", "špiljski sustav")


def entrance_kind_from_ticks(ticked) -> str | None:
    """"pit" / "horizontal" from the OSZ's ticked *Vrsta objekta*, None when the
    ticks say nothing or contradict each other."""
    keys = {normalize_lookup_key(label) for label in ticked}
    pit = any(normalize_lookup_key(t) in keys for t in _PIT_ENTRANCE_TICKS)
    horizontal = any(normalize_lookup_key(t) in keys for t in _HORIZONTAL_ENTRANCE_TICKS)
    if pit and not horizontal:
        return "pit"
    if horizontal and not pit:
        return "horizontal"
    return None


def _tenths(value) -> str:
    """One decimal with a comma (user, 2026-10-03): 0.57 → "0,6", 13.55 → "13,6"."""
    return f"{math.floor(float(value) * 10 + 0.5) / 10:.1f}".replace(".", ",")


def entrance_values(block, kind: str | None = None) -> tuple[dict[str, str], str | None, list[str]]:
    """(cells, reading used, notes) from the finisher's ``entrance_size`` block.

    ``broj_ulaza`` is the count of entrance signs the finisher saw. The two
    size cells come from the ``pit`` or the ``horizontal`` reading - ``kind``
    when the zapisnik's ticks say so, else the finisher's geometric guess
    ``kind_geo``. An entrance nobody marked (``witnessed`` false, rule 5)
    gives no size, only a note telling the operator to draw the sign.
    """
    notes: list[str] = []
    if not isinstance(block, dict):
        return {}, None, notes
    out: dict[str, str] = {}
    count = block.get("count")
    if isinstance(count, int) and not isinstance(count, bool) and count > 0:
        out["broj_ulaza"] = str(count)
    if not block.get("witnessed"):
        notes.append(
            "Ulaz na nacrtu nije označen (nema znaka ulaza ni površinskog vlaka) – Širina i "
            "Visina/duljina ulaza ostaju prazne; nacrtaj znak ulaza na ulaznoj stanici i ponovi KORAK 3."
        )
        return out, None, notes
    used = kind if kind in ("pit", "horizontal") else block.get("kind_geo")
    reading = block.get("pit") if used == "pit" else block.get("horizontal")
    if not isinstance(reading, dict):
        return out, used, notes
    first = reading.get("width_m")
    second = reading.get("length_m") if used == "pit" else reading.get("height_m")
    if used == "pit" and first is not None and second is not None and first > second:
        first, second = second, first          # Širina is the smaller number
    if first is not None:
        out["sirina_ulaza"] = _tenths(first)
    if second is not None:
        out["visina_duljina_ulaza"] = _tenths(second)
    return out, used, notes


def _resolve_dimensions(folder: Path | None, result: PrefillResult) -> None:
    """Fill the four "Karakteristike objekta" numbers from the newest 3N
    ``<name>_dimenzije.json`` in the cave's intake leaf (user, 2026-10-02).

    The file is the cSurvey route's artifact (``csurvey_driver.py``
    ``finish_and_print``) and is read directly — the same file 4S's
    sastavnica prints its title block from, mapped the same way, so the
    zapisnik and the nacrt agree. Fail-soft: no file or an unreadable one is
    a note and leaves the fields untouched; ``"calculated": false`` still
    fills, with a "provjeri" note (as 4S does).
    """
    if folder is None:
        return
    try:
        found = sorted(folder.glob("*_dimenzije.json"),
                       key=lambda path: path.stat().st_mtime, reverse=True)
    except OSError:
        found = []
    if not found:
        result.notes.append(
            f"U mapi {folder.name} nema <ime>_dimenzije.json (nacrt još nije "
            "izrađen) – Duljina/Dubina ostaju prazne; ponovi prefill nakon nacrta."
        )
        return
    path = found[0]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        result.notes.append(
            f"Ne mogu pročitati {path.name} ({exc.__class__.__name__}) – "
            "Duljina/Dubina nisu popunjene iz nacrta."
        )
        return
    if not isinstance(data, dict):
        result.notes.append(
            f"{path.name} nije JSON objekt – Duljina/Dubina nisu popunjene iz nacrta."
        )
        return

    values = dimension_values(data)
    result.dimensions_source = path.name
    if not data.get("calculated"):
        result.notes.append(f"{path.name}: survey nije izračunat – provjeri duljine.")
    for key, value in values.items():
        result.fields[key] = FieldValue(value=value, source=DIMENSION_SOURCE,
                                        note=path.name)
    block = data.get("entrance_size")
    if isinstance(block, dict):
        # Project 0005: Broj / Širina / Visina ulaza. The pit-vs-horizontal
        # choice is redone in _migrate_old_osz once the zapisnik's ticks are known.
        result.entrance_size = block
        entrance, kind, enotes = entrance_values(block)
        result.entrance_kind = kind
        for key, value in entrance.items():
            result.fields[key] = FieldValue(value=value, source=DIMENSION_SOURCE,
                                            note=path.name)
        result.notes.extend(enotes)
        if entrance:
            result.notes.append(
                f"Ulaz iz nacrta ({path.name}, {kind or '?'}): "
                + ", ".join(f"{key}={value}" for key, value in entrance.items())
            )
    if values:
        result.notes.append(
            f"Duljine iz nacrta ({path.name}): "
            + ", ".join(f"{key}={value}" for key, value in values.items())
        )
    else:
        result.notes.append(f"{path.name} nema izmjerenih duljina (sve 0) – polja ostaju prazna.")


def dimension_values(dims: dict) -> dict[str, str]:
    """The OSZ cells the dimensions JSON answers, as the zapisnik writes them.

    Bare whole metres, unsigned: the v10 headers already say ``(m)``, legacy
    zapisnici record ``Dubina: 45 m`` positive (``legacy.to_v10_fields``),
    ``osz dopune`` parses the cell back into SB's positive Dubina, and 4S's
    ``_depth`` adds the minus itself — a signed cell would print fine there but
    disagree with SB in the dopune. Whole metres match what the nacrt's
    title block prints from the same file. Zero means "not surveyed" → absent.

    Mapping as 4S's ``_dimension_values``: ``l`` stvarna duljina, ``pl``
    tlocrtna (horizontalna) duljina; depth below the entrance prefers the
    finisher's own ``nvr_m`` over cSurvey's bounding-box ``nvr`` (a symbol
    drawn above the entrance inflates the latter); the visinska razlika is the
    finisher's depth + height (``nvr_m`` + ``pvr_m``, the height counting only
    stations above the entrance), else cSurvey's ``vr``, else ``nvr`` + ``pvr``
    — and never less than the depth.
    """
    def metres(value) -> float | None:
        if value is None or isinstance(value, bool):
            return None
        try:
            return abs(float(value))
        except (TypeError, ValueError):
            return None

    nvr = metres(dims["nvr_m"] if dims.get("nvr_m") is not None else dims.get("nvr"))
    pvr = metres(dims["pvr_m"] if dims.get("pvr_m") is not None else dims.get("pvr"))
    # The finisher's own depth + height win over cSurvey's ``vr`` (user,
    # 2026-10-07): the height above the entrance is only a shot higher than the
    # entrance station, so a cave that only goes down has the span equal to its
    # depth (SB 1325: vr 8 beside Dubina 10).
    if dims.get("nvr_m") is not None or dims.get("pvr_m") is not None:
        span = (nvr or 0.0) + (pvr or 0.0)
    else:
        span = metres(dims.get("vr"))
        if span is None and (nvr is not None or pvr is not None):
            span = (nvr or 0.0) + (pvr or 0.0)
    # The span contains the depth, so it is never smaller.
    if nvr is not None and (span is None or span < nvr):
        span = nvr

    out: dict[str, str] = {}
    for key, number in (("duljina", metres(dims.get("l"))),
                        ("horizontalna_duljina", metres(dims.get("pl"))),
                        ("dubina", nvr),
                        ("visinska_razlika", span)):
        if number is not None and round(number):
            out[key] = str(round(number))
    return out


def _same_measurement(recorded: str, measured: str) -> bool:
    """Whether an older OSZ's number is the SAME measurement as the survey's
    whole metres — ``40,3`` / ``40 m`` / ``-9`` against ``40`` / ``9``. Then
    the recorder's text stays (it is no less true and maybe more precise), so
    a re-run does not churn the document. Anything not purely a number
    ("oko 40", "?") is a hedge the measurement replaces."""
    text = recorded.strip().lower().removesuffix("m").strip().replace(",", ".")
    try:
        number = abs(float(text))
        target = abs(float(measured.replace(",", ".")))
    except ValueError:
        return False
    if "," in measured or "." in measured:
        # the entrance cells carry one decimal (project 0005)
        return round(number, 1) == round(target, 1)
    # Half up, not Python's half-to-even: "8,5" is not the measurement 8
    # (SB 1325 kept a stale 8,5 that way).
    return math.floor(number + 0.5) == math.floor(target + 0.5)


# ── migration of an older OSZ found in the intake leaf ───────────────
# Identity/location fields where the fresh prefill (SB + finders) wins and
# an older OSZ's differing value is only a note. Everything else — the
# narratives, team metadata, dimensions, dates — is content a person wrote
# and migrates verbatim into empty fields.
_PREFILL_WINS = {
    "ime_objekta", "sinonimi", "x_htrs", "y_htrs", "kota_ulaza", "izvor_kote",
    "izvor_koordinata", "zupanija", "grad_opcina", "najblize_mjesto",
    "lokalitet", "broj_plocice",
}


def _existing_intake_folder(settings: Settings, serial: int) -> Path | None:
    subdir = settings.archive_dirs.get("intake_dir")
    if not settings.local_drive_root or not subdir:
        return None
    intake_root = settings.local_drive_root / subdir
    if not intake_root.is_dir():
        return None
    return _find_intake_folder(intake_root, serial)


def _find_old_osz(folder: Path, result: PrefillResult) -> Path | None:
    """The OSZ document already in the leaf, by the shared selection rules
    (`dopune.pick_osz_docx`); an ambiguous set is reported and skipped."""
    from cave_dossier.osz.dopune import pick_osz_docx

    path, pool = pick_osz_docx(folder)
    if pool:
        result.notes.append(
            "Više OSZ kandidata u intake mapi – migracija preskočena: "
            + ", ".join(f.name for f in pool)
        )
    return path


def _migrate_old_osz(old_path: Path, result: PrefillResult, run_dir: Path):
    """Lift the old document's content into the result; returns the
    extracted ``OszContent`` (None when nothing could be read).

    Two readers, tried in order: the v10 address reader (an older prefill
    someone filled in), then the LEGACY parser ported from crospeleo's
    OSZParser — the pre-v10 zapisnici that make up the actual archive
    (user, 2026-08-31). The legacy path maps canonical keys onto v10
    fields and turns bold-marked selections into checkbox ticks.
    """
    from cave_dossier.osz import reader as reader_mod

    raw_dump: dict = {}
    try:
        content = reader_mod.read_osz_content(old_path)
        raw_dump = {"reader": "v10", "fields": content.fields,
                    "ticked": list(content.ticked)}
    except reader_mod.OszReadError:
        from cave_dossier.osz import legacy as legacy_mod

        try:
            legacy_content = legacy_mod.parse_legacy_osz(old_path)
        except legacy_mod.LegacyParseError as exc:
            result.notes.append(
                f"Postojeći OSZ ({old_path.name}) nije čitljiv ni kao v10 ni kao "
                f"legacy zapisnik – migracija preskočena ({exc}). Migriraj ručno."
            )
            return None
        fields, ticks, legacy_notes = legacy_mod.to_v10_fields(legacy_content)
        result.notes.extend(legacy_notes)
        content = reader_mod.OszContent(fields=fields, ticked=tuple(ticks))
        raw_dump = {"reader": "legacy", "fields": fields, "ticked": ticks,
                    "canonical": legacy_content.fields,
                    "bold_selections": legacy_content.bold_selections}

    result.migrated_from = old_path.name
    (run_dir / "stari_osz.json").write_text(
        json.dumps({"file": str(old_path), **raw_dump},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    _apply_entrance_kind(result, content.ticked)

    carried = 0
    for key, value in content.fields.items():
        if not value:
            continue
        existing = result.fields.get(key)
        if existing is None or not existing.value:
            result.fields[key] = FieldValue(value=value, source="stari-osz")
            carried += 1
        elif key == "lokalitet" and existing.source == "operator":
            # The operator chose on the map (D1): an old document's extra
            # tokens are exactly what they may have unticked.
            continue
        elif key == "lokalitet":
            # SB carries ONE locality by convention; the OSZ keeps multiple
            # (user, 2026-09-01, SB 1252). Merge: SB's value is always in,
            # the old document's additional localities survive.
            merged = merge_locality(existing.value, value)
            if _canon(merged) != _canon(existing.value):
                result.fields[key] = FieldValue(value=merged, source="sb+stari-osz")
                carried += 1
        elif existing.source == DIMENSION_SOURCE:
            # The survey's measurement is a fact (user, 2026-10-02): it beats
            # the recorded number unless both say the same thing, in which
            # case the recorder's text stays (no churn, no lost decimals).
            if _same_measurement(value, existing.value):
                if _canon(existing.value) != _canon(value):
                    result.fields[key] = FieldValue(value=value, source="stari-osz",
                                                    note=f"potvrđeno nacrtom ({existing.note})")
            else:
                preview = " ".join(value.split())[:60]
                result.notes.append(
                    f"Stari OSZ ({key}): '{preview}' ≠ izmjera iz nacrta "
                    f"'{existing.value}' – zadržana izmjera."
                )
        elif _old_osz_wins(key, existing):
            # Recorded content beats what the fresh prefill merely assumed:
            # the GPS default, the shared pristup template, and the inferred
            # Izvor kote / Izvor koordinata labels.
            if _canon(existing.value) != _canon(value):
                result.fields[key] = FieldValue(value=value, source="stari-osz")
                carried += 1
        elif _canon(existing.value) != _canon(value):
            preview = " ".join(value.split())
            if len(preview) > 60:
                preview = preview[:57] + "…"
            result.notes.append(
                f"Stari OSZ ({key}): '{preview}' ≠ nova vrijednost "
                f"'{existing.value}' – zadržana nova."
                if key in _PREFILL_WINS else
                f"Stari OSZ ({key}) se razlikuje: '{preview}' – zadržana nova vrijednost."
            )
    result.ticked_checkboxes = sorted(content.ticked)
    result.notes.append(
        f"Migrirano iz {old_path.name}: {carried} polja + "
        f"{len(content.ticked)} kućica."
    )
    return content


def _apply_entrance_kind(result: PrefillResult, ticked) -> None:
    """Redo Širina/Visina ulaza from the finisher's block when the zapisnik's
    *Vrsta objekta* names a different kind of entrance than the geometry
    guessed (kilavčeva pljeskavica: a pit whose rim reads as a slope)."""
    block = result.entrance_size
    if not block:
        return
    kind = entrance_kind_from_ticks(ticked)
    if kind is None or kind == result.entrance_kind:
        return
    values, used, _notes = entrance_values(block, kind)
    for key in ("sirina_ulaza", "visina_duljina_ulaza"):
        if key in values:
            result.fields[key] = FieldValue(value=values[key], source=DIMENSION_SOURCE,
                                            note=f"vrsta ulaza po OSZ-u: {kind}")
        else:
            result.fields.pop(key, None)
    result.notes.append(
        f"Vrsta ulaza po OSZ-u ({kind}) ≠ geometrija nacrta ({block.get('kind_geo')}) – "
        f"Širina/Visina ulaza po OSZ-u."
    )
    result.entrance_kind = used


def merge_locality(sb_value: str, osz_value: str) -> str:
    """SB's locality tokens first, then the old OSZ's additional ones —
    diacritic-fold deduplicated, comma-joined."""
    tokens: list[str] = []
    seen: set[str] = set()
    for raw in re.split(r"[,;/]+", sb_value) + re.split(r"[,;/]+", osz_value):
        token = raw.strip()
        key = normalize_lookup_key(token)
        if token and key not in seen:
            seen.add(key)
            tokens.append(token)
    return ", ".join(tokens)


def _old_osz_wins(key: str, existing: FieldValue) -> bool:
    """Whether a recorded old-OSZ value outranks the fresh prefill's.

    SB + finder facts stand (``_PREFILL_WINS`` semantics), but a value the
    prefill only ASSUMED — the GPS default, the pristupi template text, an
    inferred source label — yields to what a person actually recorded.
    The exception is the LiDAR flag: 'known in advance' (user, 2026-08-30)
    stays authoritative even against an older document.
    """
    if existing.source in ("default", "pristup-template"):
        return True
    return key in ("izvor_kote", "izvor_koordinata") and existing.source != "lidar-flag"


def _karta_newly_embedded(old_osz_path: Path | None, png_bytes: bytes | None) -> bool:
    """True when this run embeds an excerpt the OLD document does not carry —
    the one change ``_content_unchanged`` cannot see (it compares text cells).

    Found live on SB 1087 (2026-09-02, prod v1.2): the first delivery ran
    before the excerpt existed, the re-run fetched it — and then left the old
    document "netaknut", still holding the template's placeholder image. The
    placeholder is ~1.5 KB; a real excerpt is a few hundred KB, so any media
    member above the threshold counts as an embedded karta.
    """
    if png_bytes is None or old_osz_path is None:
        return False
    try:
        with zipfile.ZipFile(old_osz_path) as zf:
            media = [info for info in zf.infolist()
                     if info.filename.startswith("word/media/")]
    except (OSError, zipfile.BadZipFile):
        return True  # unreadable old document — deliver the fresh one
    return not any(info.file_size > 20_000 for info in media)


def _content_unchanged(old_content, result: PrefillResult) -> bool:
    """True when the freshly assembled document says exactly what the old
    one already says — then the old file stays as-is (idempotent re-runs
    must not grow a _stari backup each time)."""
    if old_content is None:
        return False
    for key, field_value in result.fields.items():
        if field_value.value is None:
            continue
        if _canon(old_content.fields.get(key) or "") != _canon(field_value.value):
            return False
    if set(result.ticked_checkboxes) != set(old_content.ticked):
        return False
    return True


def _canon(text: str) -> str:
    return " ".join(text.replace(";", " ").replace("\n", " ").split()).lower()


# ── outputs ──────────────────────────────────────────────────────────
def _write_docx(target: Path, result: PrefillResult, png_bytes: bytes | None,
                serial: int) -> None:
    doc = OszDocument(TEMPLATE_PATH)
    for key, field_value in result.fields.items():
        addr = V10.get(key)
        if addr is None or field_value.value is None:
            continue
        if addr.kind == "sdt_cell":
            # Multi-line values become <w:br/>-separated lines — a control
            # must stay single-paragraph (see osz/writer.py).
            doc.fill_sdt_cell(addr.table, addr.row, addr.cell,
                              field_value.value.split("\n"))
        elif addr.kind == "sdt_inline":
            doc.fill_sdt_inline(addr.table, addr.row, addr.cell,
                                field_value.value.split("\n"))
        else:
            doc.fill_plain(addr.table, addr.row, addr.cell,
                           field_value.value.replace("\n", "; "))
    if result.ticked_checkboxes:
        missing = doc.tick(set(result.ticked_checkboxes))
        for label in sorted(missing):
            result.notes.append(f"Kućica iz starog OSZ-a nije nađena u v10: '{label}'")
    if png_bytes is not None:
        doc.embed_png(KARTA_FRAME.table, KARTA_FRAME.row, KARTA_FRAME.cell,
                      png_bytes, f"{_sb_prefix(serial)}.png")
    doc.save(target)


def _deliver(settings: Settings, cave: CaveRow, serial: int, docx_path: Path,
             docx_name: str, result: PrefillResult, *,
             intake_folder: Path | None = None,
             old_osz_path: Path | None = None,
             unchanged: bool = False) -> Path | None:
    """Copy into the cave's per-cave INTAKE folder (user, 2026-08-30).

    The intake leaf under ``!Za digitalizirat`` is where the cave's survey
    files, photos and OSZ live together — so the prefill lands there, and
    CREATES the folder when the cave has none yet (named
    ``SB_<broj>_<Ime>[_<Sinonimi>][_<Autori>]``, the existing intake
    convention with the identity components the user listed). An existing
    ``SB_<broj>_…`` leaf anywhere in the tree is reused — leaves may sit
    inside hand-made container folders (!!Mune, Tin, …).

    Migration handshake: when an old OSZ was lifted into this document, the
    old file is RENAMED to a ``…_stari_<datum>`` backup first; when the new
    document says nothing the old one doesn't, the old file simply stays
    (idempotent re-runs must not pile up backups).

    Fail-soft — the run-dir copy is always the fallback (folder open,
    Drive mount offline, …).
    """
    subdir = settings.archive_dirs.get("intake_dir")
    if not settings.local_drive_root or not subdir:
        result.notes.append(
            "Nije konfiguriran archive.intake_dir / LOCAL_DRIVE_ROOT – "
            "dokument je ostao samo lokalno."
        )
        return None
    intake_root = settings.local_drive_root / subdir
    try:
        if not intake_root.is_dir():
            result.notes.append(
                f"Intake mapa nije dostupna ({intake_root}) – dokument je ostao lokalno."
            )
            return None
        folder = intake_folder or _find_intake_folder(intake_root, serial)
        if folder is None:
            folder = intake_root / intake_folder_name(cave, serial, settings)
            folder.mkdir(parents=True, exist_ok=True)
            result.notes.append(f"Stvorena intake mapa: {folder.name}")
        target = folder / docx_name

        if old_osz_path is not None and unchanged:
            result.notes.append(
                f"{old_osz_path.name} već sadrži sve što i novi dokument – "
                "ostavljen netaknut."
            )
            return old_osz_path

        # A zapisnik open in Word (its ~$ lock file beside it): renaming the
        # old file or overwriting the target would fail — or, on a Drive
        # mount, half-succeed and leave only a _stari backup in the leaf.
        # Touch nothing; the run-dir copy is the result.
        for candidate in (target, old_osz_path):
            lock = _word_lock(candidate) if candidate is not None else None
            if lock is not None:
                result.notes.append(
                    f"{_LOCKED_NOTE} ({lock.name}). Novi dokument je ostao lokalno: "
                    f"{docx_path}. Ako Word nije otvoren, obriši zaostalu "
                    f"datoteku {lock.name} iz mape {lock.parent.name}."
                )
                return None

        backup = None
        if old_osz_path is not None and old_osz_path.exists():
            backup = _backup_path(old_osz_path)
            old_osz_path.rename(backup)
        try:
            shutil.copy2(docx_path, target)
        except OSError:
            if backup is not None:
                # Undo the rename so the leaf is never left with only a backup.
                try:
                    backup.rename(old_osz_path)
                except OSError:
                    result.notes.append(
                        f"Stari OSZ je ostao preimenovan u {backup.name} – vrati ime ručno."
                    )
            raise
        if backup is not None:
            result.notes.append(f"Stari OSZ sačuvan kao: {backup.name}")
    except PermissionError as exc:
        result.notes.append(
            f"{_LOCKED_NOTE} (ili ga drži sinkronizacija: {exc}). "
            f"Novi dokument je ostao lokalno: {docx_path}."
        )
        return None
    except OSError as exc:
        result.notes.append(
            f"Isporuka na Drive nije uspjela ({exc.__class__.__name__}: {exc}) – "
            f"dokument je ostao lokalno; zatvori {docx_name} u Wordu / pričekaj "
            "mrežu i ponovi."
        )
        return None
    return target


_LOCKED_NOTE = "OSZ je otvoren u Wordu – zatvori ga i ponovi"


def _word_lock(path: Path) -> Path | None:
    """The Word owner file (``~$…``) for *path*, when one sits beside it.

    Word names it after the document with the first one or two characters
    replaced (``SB_1220_OSZ.docx`` → ``~$_1220_OSZ.docx``; a short name gets
    the prefix outright), so the match is "the document's name ends with the
    lock's tail, at most two characters shorter". A stale lock left by a
    crashed Word counts too — the note tells the operator to delete it.
    """
    try:
        names = [entry for entry in path.parent.iterdir() if entry.name.startswith("~$")]
    except OSError:
        return None
    name = path.name.lower()
    for lock in names:
        tail = lock.name[2:].lower()
        if tail and name.endswith(tail) and len(name) - len(tail) <= 2:
            return lock
    return None


def _backup_path(old_path: Path) -> Path:
    """``<ime>_stari_<datum>.docx`` beside the original, counter on clash."""
    base = f"{old_path.stem}_stari_{date.today().isoformat()}"
    candidate = old_path.with_name(f"{base}{old_path.suffix}")
    counter = 2
    while candidate.exists():
        candidate = old_path.with_name(f"{base}_{counter}{old_path.suffix}")
        counter += 1
    return candidate


def _find_intake_folder(intake_root: Path, serial: int) -> Path | None:
    """The cave's existing ``SB_<broj>_…`` leaf, padded or not, anywhere in
    the intake tree; None when the cave has no folder yet."""
    return find_cave_leaf(intake_root, serial)


def intake_folder_name(cave: CaveRow, serial: int, settings: Settings) -> str:
    """``SB_<broj>_<Ime>[_<Sinonimi>][_<Autori>]`` — the components the user
    listed (2026-08-30), sanitized for Windows/Drive, empties skipped.
    Serial stays unpadded, matching the existing intake folders.

    Public because every step that may have to CREATE a cave's leaf must name
    it identically — `osz prefill` delivering a zapisnik, `photos pull-staged`
    pulling queued photos in."""
    parts = [f"{SB_PREFIX}{serial}", cave.object_name or ""]
    parts.append(_sb_text(cave, _field_column(settings, "synonyms")) or "")
    parts.append(_sb_text(cave, settings.sb_drawing_authors_column) or "")
    cleaned = [_sanitize_component(part) for part in parts]
    name = "_".join(part for part in cleaned if part)
    return name[:120].rstrip("._ ")


def _sanitize_component(text: str) -> str:
    text = re.sub(r'[<>:"/\\|?*]', " ", text)
    text = text.replace(";", ",")
    return " ".join(text.split()).strip("._ ")


def write_sb_updates(path: Path, serial: int, updates: list[SBUpdate]) -> None:
    """The dopune-sb.csv review list. Public: the sastavnica prefill (2.1e)
    writes the same list from the same finders."""
    # Same CSV dialect as satellites/sync and !georef_zapisi.csv: comma,
    # CRLF, BOM — Excel opens it right on this machine's list separator.
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\r\n")
        writer.writerow(SB_UPDATES_CSV_COLUMNS)
        for update in updates:
            writer.writerow([serial, update.column, update.value, update.source, update.note])


# ── SB cell helpers ──────────────────────────────────────────────────
def _field_column(settings: Settings, key: str) -> str | None:
    return settings.sb_field_columns.get(key)


def _sb_text(cave: CaveRow, column: str | None) -> str | None:
    if not column:
        return None
    return SBReader._cell_as_text(cave.values, column) or None


def _sb_float(cave: CaveRow, column: str | None) -> float | None:
    return parse_optional_float(_sb_text(cave, column))


def _sb_prefix(serial: int) -> str:
    return f"{SB_PREFIX}{georef.padded_serial(serial)}"


def _round_kota(value: float | None) -> float | None:
    """Whole metres, half rounding up (671.5 → 672, not banker's 672/670)."""
    return None if value is None else float(math.floor(value + 0.5))


def _format_number(value: float) -> str:
    """Croatian rendering: integers bare, decimals with a comma."""
    if float(value).is_integer():
        return str(int(value))
    return f"{value:g}".replace(".", ",")
