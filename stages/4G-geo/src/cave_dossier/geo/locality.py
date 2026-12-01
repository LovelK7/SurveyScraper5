"""Locality finder: županija / grad-općina / najbliže mjesto / lokalitet.

Restructured from crospeleo-automation ``locality/locality_enricher.py``
(docs/PORTING.md). That enricher CORRECTS fields parsed out of a filled OSZ;
this finder SYNTHESIZES values for a possibly empty SB row, under the 2.1b
precedence rule (user, 2026-08-30): **SB wins** — an SB value is never
replaced, only annotated when the geographic evidence disagrees; an empty
one is filled from DGU/RGI.

The battle-tested heuristics are ported verbatim: the settlement screening
radius (Veli Brgud case), the locality append radius, the asymmetric fuzzy
cutoffs, and the ``vrstaobiljezja`` exclusion list (object 525's chapel).
"""

from __future__ import annotations

import logging

from cave_dossier.core.config import Settings
from cave_dossier.geo.admin_lookup import AdminLookup
from cave_dossier.geo.models import LocalityFinding, NamedPlaceHit
from cave_dossier.geo.regional import RegionalLookup
from cave_dossier.geo.rgi_client import RGIClient, RGIClientConfig
from cave_dossier.geo.toponym_matcher import fuzzy_best_match, normalize_for_matching

# Wider radius to catch a nearby settlement whose polygon edge sits just
# beyond the RGI query (Veli Brgud, 2026-05-12: its naselje polygon is ~3 km
# from cave 843's entrance, outside the 2 km RGI hits, yet its name had been
# smuggled into the OSZ as "lokalitet").
_NASELJE_SCREEN_RADIUS_M = 5_000.0

# Closest non-settlement RGI hit within this radius fills an empty Lokalitet.
_LOCALITY_APPEND_RADIUS_M = 1_500.0

# Fuzzy-match cutoffs.  nearest_place uses 75 because recorded values often
# carry case / spelling drift from the formal naselje name; locality tokens
# use 85 because only a confident settlement match should be flagged.
_NEAREST_PLACE_MATCH_CUTOFF = 75.0
_LOCALITY_SETTLEMENT_CUTOFF = 85.0

# vrstaobiljezja values that are NOT suitable as a "Lokalitet" hint.
# RGI uses freeform Croatian for this field, so we match by substring on
# the accent-folded lowercase text.  Stems are deliberately short so a
# single keyword covers all inflections / diminutives — e.g. ``kapel``
# matches both ``kapela`` and ``kapelica``.
#
# Three exclusion categories:
#   1. Infrastructure (roads, transit, hospitality) — not landform.
#   2. Populated places — those belong on "Najbliže mjesto" instead.
#   3. Religious / commemorative point features — chapels, churches,
#      monuments etc. are precise man-made points, not the surrounding
#      terrain a cave belongs to.  Object 525 ("Bunker iznad Trinajstići
#      1", 2026-05-24) surfaced this gap: a 420-m-away chapel "Majke
#      Božje od Zdravlja" was appended as the cave's Lokalitet.
_NON_LOCALITY_VRSTA_KEYWORDS = (
    # 1. Infrastructure
    "cesta",
    "autocesta",
    "postaja",
    "crpka",
    "odmoriste",
    "prijelaz",
    "hotel",
    "restoran",
    "motel",
    "kamp",
    "kolodvor",
    "parkiraliste",
    # 2. Populated places (go to Najbliže mjesto). "zasel" (zaselak /
    #    zaseok) added 2026-08-30: SB routinely names hamlets, and the
    #    first sweep showed RGI-typed zaselak hits would otherwise slip
    #    into an empty Lokalitet. "naselj" (was "naselje") since 2026-12-01:
    #    "dio gradskog naselja" slipped through (SB 407 got 'Kolavići').
    "naselj",
    "zasel",
    # 3. Religious / commemorative point features
    "kapel",      # kapela / kapelica
    "crkv",       # crkva / crkvica
    "samostan",
    "manastir",
    "katedral",
    "bazilik",
    "svetis",     # svetište
    "zvonik",
    "spomenik",
)

# Why a keyword excludes a hit — the locality map (4G project 0001) shows it
# beside an unsuitable name. Keys are the three categories above.
_SETTLEMENT_KEYWORDS = ("naselj", "zasel")
# Settlement / administrative types matched as the WHOLE value — "selo" as a
# substring would hit far too much (1,193 RGI points are plain "selo").
_SETTLEMENT_TYPES = frozenset({"selo", "grad (jls)", "opcina", "zupanija", "drzava", "glavni grad"})
# Generic TK25 labels, not names (T9 sweep, 2026-12-01): RGI carries 831
# points NAMED "Jama" and 306 "Spilja" typed 'ostalo' — the map's label for
# *a* cave (SB 399's auto pick was a "Jama" 8 m from its own entrance) —
# and 74 "Škola". A name from this set is generic when its type is 'ostalo'
# (or empty) or the type says the same word ("Jama" typed 'jama').
_GENERIC_LABELS = frozenset({"jama", "spilja", "pecina", "ponor", "skola", "groblje",
                             "crkva", "kapela", "bunar", "zdenac", "lokva", "izvor",
                             "vrelo", "kamenolom"})
_REASON_GENERIC = "opća oznaka s karte, nije ime"
# 4. Buildings and infrastructure (T9 sweep, 2026-12-01: SB 386's auto pick
#    was a quarry 'Kave', SB 407's 'Područna škola Veprinac'). Checked
#    against all 269 RGI types: these stems hit 106 man-made types and no
#    natural one — "skola", not "skol", which would also hit the islets
#    'otočić, školj, škoj…'.
_BUILDING_KEYWORDS = (
    "skola", "groblj", "krematorij", "vatrogas", "posta ", "tvornic", "vrtic", "ambulant",
    "bolnic", "muzej", "kazalist", "bibliotek", "knjiznic", "sveucilist", "kamenolom",
    "pilana", "ciglan", "trafostanic", "crpna", "vodovod", "brana", "most", "tunel",
    "vijadukt", "nadvoznjak", "luka", "marina", "svjetionik", "stadion", "sportski",
    "trgovack", "trznic", "zatvor", "rudnik", "deponij", "silos", "elektran", "plinar",
    "toplan", "betonar", "rafinerij", "cementar", "brodogradilist", "zracn", "aerodrom",
    "helidrom", "letjelist", "pruga", "skela", "gat,", "riva", "ulica", "trg", "zgrad",
    "dvorac", "kurija", "mlin", "vodenic", "dom", "farma", "gospodarstvo", "zona",
    "odasiljac", "televizij", "carinarn", "institut", "vinarij", "sajmist", "streljan",
    "golf", "hipodrom", "motodrom", "zicara", "zoo", "botanicki", "bazen", "dzamij",
    "sinagog", "naftovod", "naftno", "plinsko polje", "solana", "pastuharn", "ergela",
    "rasadnik", "plastenik", "reciklaz", "utociste", "vodotoranj", "mareograf",
    "sumarska kuca",
)
_REASON_BUILDING = "građevina ili infrastruktura"
_SACRAL_KEYWORDS = ("kapel", "crkv", "samostan", "manastir", "katedral", "bazilik",
                    "svetis", "zvonik", "spomenik")
_REASON_SETTLEMENT = "naselje – ide u 'Najbliže mjesto'"
_REASON_SACRAL = "sakralni ili spomen objekt"
_REASON_INFRASTRUCTURE = "prometnica ili ugostiteljski objekt"

logger = logging.getLogger(__name__)


def is_topographic_locality_feature(vrsta: str | None, name: str | None = None) -> bool:
    """True when an RGI ``vrstaobiljezja`` belongs in "Lokalitet".

    Returns ``True`` for an unknown / empty classification (conservative —
    keep candidates we can't classify); ``False`` only on a substring match
    against ``_NON_LOCALITY_VRSTA_KEYWORDS`` (road, settlement, chapel, …).
    """
    return unsuitable_reason(vrsta, name) is None


def unsuitable_reason(vrsta: str | None, name: str | None = None) -> str | None:
    """Why an RGI hit does not belong in "Lokalitet" (Croatian, for the
    operator), or None when it does. ``name`` enables the generic-label check."""
    normalised = normalize_for_matching(vrsta or "")
    if name:
        folded = normalize_for_matching(name)
        if folded in _GENERIC_LABELS and (normalised in ("", "ostalo") or folded in normalised):
            return _REASON_GENERIC
    if not normalised:
        return None
    if normalised in _SETTLEMENT_TYPES:
        return _REASON_SETTLEMENT
    if any(kw in normalised + " " for kw in _BUILDING_KEYWORDS):
        return _REASON_BUILDING
    matched = [kw for kw in _NON_LOCALITY_VRSTA_KEYWORDS if kw in normalised]
    if not matched:
        return None
    if any(kw in _SETTLEMENT_KEYWORDS for kw in matched):
        return _REASON_SETTLEMENT
    if any(kw in _SACRAL_KEYWORDS for kw in matched):
        return _REASON_SACRAL
    return _REASON_INFRASTRUCTURE


def pick_auto_lokalitet(hits: list[NamedPlaceHit]) -> NamedPlaceHit | None:
    """The hit the finder would put in an empty Lokalitet: the closest
    topographic one within ``_LOCALITY_APPEND_RADIUS_M`` (hits distance-sorted)."""
    for hit in hits:
        if not hit.geografskoime:
            continue
        if not is_topographic_locality_feature(hit.vrstaobiljezja, hit.geografskoime):
            continue
        if hit.distance_m is not None and hit.distance_m > _LOCALITY_APPEND_RADIUS_M:
            return None
        return hit
    return None


def auto_lokalitet_names(hits: list[NamedPlaceHit], regional=None) -> list[str]:
    """The automatic Lokalitet, small -> regional: the closest topographic
    name (pick_auto_lokalitet), then - D8, user 2026-12-01 - regional names
    only when an extent backs them: the island the cave is on, the protected
    areas containing it (``regional``: a name or a list, smallest first)."""
    names: list[str] = []
    hit = pick_auto_lokalitet(hits)
    if hit is not None:
        names.append(hit.geografskoime)
    extra = [regional] if isinstance(regional, str) else list(regional or [])
    for name in extra:
        if name and all(normalize_for_matching(name) != normalize_for_matching(n) for n in names):
            names.append(name)
    return names


def split_locality(text: str) -> list[str]:
    """A Lokalitet value's tokens (comma / semicolon / slash separated)."""
    return _split_locality(text)


def build_finder(settings: Settings, *, offline: bool = False) -> "LocalityFinder":
    """A LocalityFinder wired to the configured data dir and RGI radius.

    ``offline=True`` (`--offline`) never touches the RGI WFS — the local
    ``rgi_named_places.gpkg`` answers instead (admin lookup is local anyway).
    """
    return LocalityFinder(
        rgi_client=RGIClient(
            RGIClientConfig(
                radius_m=settings.geo_rgi_radius_m,
                offline_dir=settings.geo_data_dir,
                offline=offline,
            )
        ),
        admin_lookup=AdminLookup(settings.geo_data_dir),
        regional_lookup=RegionalLookup(settings.geo_data_dir),
    )


class LocalityFinder:
    """Synthesize the four OSZ locality fields for one entrance point."""

    def __init__(self, rgi_client: RGIClient, admin_lookup: AdminLookup,
                 regional_lookup: RegionalLookup | None = None) -> None:
        self.rgi_client = rgi_client
        self.admin_lookup = admin_lookup
        # The island the cave is on joins the automatic Lokalitet (D8);
        # None keeps the finder to RGI's points alone.
        self.regional_lookup = regional_lookup

    def locate(
        self,
        x_htrs: float,
        y_htrs: float,
        sb_lokalitet: str | None = None,
        sb_najblize_mjesto: str | None = None,
        hits: list[NamedPlaceHit] | None = None,
    ) -> LocalityFinding:
        """``hits``: an RGI answer the caller already has (the locality map
        queries a wider radius once and passes the configured-radius subset),
        so the finder does not ask RGI a second time."""
        finding = LocalityFinding()

        admin = self.admin_lookup.lookup(x_htrs, y_htrs)
        finding.admin_available = admin.source != "unavailable"
        if not finding.admin_available:
            finding.notes.append(
                "DGU administrativne granice nisu dostupne – pokreni "
                "`cavedossier geo fetch-data` (Županija/Grad-općina ostaju prazni)."
            )
        finding.zupanija = admin.zupanija
        finding.grad_opcina = admin.opcina

        if hits is None:
            hits = self.rgi_client.query_nearby(x_htrs, y_htrs)
        finding.rgi_hits = hits
        finding.rgi_offline_fallback = self.rgi_client.used_offline_fallback
        if finding.rgi_offline_fallback:
            reason = ("offline način" if self.rgi_client.config.offline
                      else "RGI WFS nedostupan")
            finding.notes.append(
                f"{reason} – korišten lokalni rgi_named_places.gpkg "
                "(podaci mogu kasniti za registrom)."
            )
        elif not hits:
            finding.rgi_available = False

        nearby_naselja = self._nearby_naselja(x_htrs, y_htrs, admin.naselje, hits)
        self._resolve_najblize_mjesto(finding, sb_najblize_mjesto, admin.naselje, nearby_naselja)
        regional: list[str] = []
        if not sb_lokalitet and self.regional_lookup is not None:
            regional = self.regional_lookup.extent_names(x_htrs, y_htrs)
        self._resolve_lokalitet(finding, sb_lokalitet, hits, nearby_naselja, regional)
        return finding

    # ── internals ────────────────────────────────────────────────────
    def _nearby_naselja(
        self,
        x: float,
        y: float,
        admin_naselje: str | None,
        hits: list[NamedPlaceHit],
    ) -> list[str]:
        """Names known to be settlements near the entrance: the widened DGU
        polygon set + the containing naselje + RGI hits of any populated-
        place type.

        Hamlets matter (2026-08-30 sweep): SB's Najbliže mjesto is often a
        zaselak (Pavletići, Čonjini, Blažići…) that is no official DGU
        naselje but IS an RGI point typed 'zaselak' — without them here,
        every such SB value was flagged as unrecognised.
        """
        names = self.admin_lookup.nearby_naselje_names(
            x, y, radius_m=_NASELJE_SCREEN_RADIUS_M
        )
        if admin_naselje and admin_naselje not in names:
            names.append(admin_naselje)
        for hit in hits:
            vrsta = normalize_for_matching(hit.vrstaobiljezja or "")
            if "naselje" in vrsta or "zasel" in vrsta:
                if hit.geografskoime and hit.geografskoime not in names:
                    names.append(hit.geografskoime)
        return names

    def _resolve_najblize_mjesto(
        self,
        finding: LocalityFinding,
        sb_value: str | None,
        admin_naselje: str | None,
        nearby_naselja: list[str],
    ) -> None:
        """Geo-admin WINS here (user, 2026-09-01, SB 1220): the DGU naselje
        of the entrance point is more certain than a hand-entered guess —
        the one field where the SB-wins precedence is reversed. SB's value
        is only the fallback when the boundary data is unavailable."""
        if admin_naselje:
            finding.najblize_mjesto = admin_naselje
            finding.najblize_mjesto_source = "geo-admin"
            if sb_value and normalize_for_matching(sb_value) != normalize_for_matching(admin_naselje):
                finding.notes.append(
                    f"Najbliže mjesto: SB kaže {sb_value!r}, geokodirano naselje "
                    f"ulazne točke je {admin_naselje!r} – upisano geokodirano "
                    "(geo-admin ima prednost)."
                )
            return
        if sb_value:
            finding.najblize_mjesto = sb_value
            finding.najblize_mjesto_source = "sb"
            if nearby_naselja and fuzzy_best_match(
                sb_value, nearby_naselja, score_cutoff=_NEAREST_PLACE_MATCH_CUTOFF
            ) is None:
                finding.notes.append(
                    f"Najbliže mjesto (SB) {sb_value!r} ne odgovara nijednom naselju "
                    f"unutar {_NASELJE_SCREEN_RADIUS_M / 1000:.0f} km (DGU granice "
                    "nedostupne za provjeru). SB vrijednost je zadržana."
                )

    def _resolve_lokalitet(
        self,
        finding: LocalityFinding,
        sb_value: str | None,
        hits: list[NamedPlaceHit],
        nearby_naselja: list[str],
        regional: list[str] | None = None,
    ) -> None:
        if sb_value:
            finding.lokalitet = sb_value
            finding.lokalitet_source = "sb"
            for token in _split_locality(sb_value):
                if nearby_naselja and fuzzy_best_match(
                    token, nearby_naselja, score_cutoff=_LOCALITY_SETTLEMENT_CUTOFF
                ) is not None:
                    finding.notes.append(
                        f"Lokalitet (SB) sadrži naselje {token!r} – naselja pripadaju "
                        "polju 'Najbliže mjesto'. SB vrijednost je zadržana."
                    )
            return
        names = auto_lokalitet_names(hits, regional)  # hits arrive distance-sorted
        if not names:
            return
        finding.lokalitet = ", ".join(names)
        finding.lokalitet_source = "geo-rgi"
        hit = pick_auto_lokalitet(hits)
        if hit is not None:
            finding.notes.append(
                f"Lokalitet iz RGI: {hit.geografskoime!r} "
                f"({hit.vrstaobiljezja or 'bez vrste'}, {hit.distance_m:.0f} m)."
                if hit.distance_m is not None
                else f"Lokalitet iz RGI: {hit.geografskoime!r}."
            )
        if regional:
            finding.notes.append("Lokalitet: objekt je unutar " + ", ".join(repr(n) for n in regional)
                                 + " (otok / zaštićeno područje).")


def _split_locality(text: str) -> list[str]:
    import re

    parts = re.split(r"[,;/]+", text)
    return [p.strip() for p in parts if p and p.strip()]
