"""Scale tiers of RGI names: mikro → lokalno → regionalno (4G project 0001).

RGI stores every name as ONE point with no extent (checked 2026-12-01: the
WFS has one feature type, ``gml:PointPropertyType``; Velebit, Ćićarija and
Biokovo are one label point each). Distance therefore ranks small features
well and regional ones not at all. What does carry scale is
``vrstaobiljezja`` — a closed vocabulary of 269 values — so the tier is read
from it. Lokalitet is written small → regional (user, 2026-12-01, D3).

Matching is on the whole accent-folded value, not a substring: the
vocabulary is closed, and substrings collide ("gora" vs "dio gore",
"polje" vs "polje u kršu"). A type not listed here is tier 1 (mikro) — the
conservative reading for anything new.
"""

from __future__ import annotations

from cave_dossier.geo.toponym_matcher import normalize_for_matching

MIKRO = 1
LOKALNO = 2
REGIONALNO = 3

TIER_LABELS = {MIKRO: "mikro", LOKALNO: "lokalno", REGIONALNO: "regionalno"}

# Regional: a single point cannot say whether the cave is on the feature.
# Spelled exactly as RGI stores them (regional.py queries the gpkg by them).
REGIONAL_TYPE_NAMES = (
    "planina",
    "gora",
    "planinski lanac",
    "polje u kršu",
    "otok",
    "poluotok",
    "otočna skupina",
    "područje",
    "park prirode",
    "nacionalni park",
    "značajni krajobraz",
    "morski predio",
)
REGIONAL_TYPES = frozenset(normalize_for_matching(t) for t in REGIONAL_TYPE_NAMES)

# Local: features a few km across (parts of mountains, valleys, plateaus) —
# distance is approximate but meaningful. Named forests are NOT here: in
# Gorski kotar they are stands well under a km, and as tier 2 they made 32
# of SB 1220's 44 'lokalno' names within 5 km (first run, 2026-12-01).
LOCAL_TYPES = frozenset(normalize_for_matching(t) for t in (
    "dio planine",
    "dio gore",
    "brdo",
    "dolina, draga",
    "udolina",
    "zaravan, tavan, visoravan",
    "polje",
    "kamenjar",
))


def tier_of(vrsta: str | None) -> int:
    """1 mikro · 2 lokalno · 3 regionalno for an RGI ``vrstaobiljezja``."""
    if not vrsta:
        return MIKRO
    folded = normalize_for_matching(vrsta)
    if folded in REGIONAL_TYPES:
        return REGIONALNO
    if folded in LOCAL_TYPES:
        return LOKALNO
    return MIKRO
