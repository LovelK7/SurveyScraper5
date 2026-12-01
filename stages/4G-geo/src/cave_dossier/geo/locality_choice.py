"""The operator's Lokalitet choice from the 4G map (4G project 0001, T7).

The dashboard's map saves the ticked names as ``lokalitet-objekt.json`` in
the cave's ``SB_`` leaf on the Drive — beside ``tdx-mapping-objekt.json``, so
it travels with the cave (user, 2026-12-01, D2). It outranks SB and the RGI
auto pick for the OSZ's Lokalitet (D1); the names are stored already in the
order they are written, small → regional (D3).

The Drive is hand-managed: the file may be deleted, opened in an editor,
saved with a BOM, its list turned into one string, or junk. Reading is
tolerant and stdlib-only (the dashboard server imports it): anything
unusable means *no choice* plus a note — never a crash, never a guess.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

CHOICE_FILE = "lokalitet-objekt.json"
CHOICE_VERSION = 1
# An entrance that moved more than this since the choice was made gets a
# warning: the names were picked around another point.
MOVED_TOLERANCE_M = 5.0


@dataclass
class LocalityChoice:
    names: list[str]
    x: float | None = None
    y: float | None = None
    saved: str | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return ", ".join(self.names)

    def moved_from(self, x: float, y: float) -> bool:
        """True when the entrance is now elsewhere than where the choice was made."""
        if self.x is None or self.y is None:
            return False
        return math.hypot(self.x - x, self.y - y) > MOVED_TOLERANCE_M


def choice_path(leaf: Path) -> Path:
    return Path(leaf) / CHOICE_FILE


def read_choice(leaf: Path | None, notes: list[str] | None = None) -> LocalityChoice | None:
    """The saved choice in ``leaf``, or None (no file / unusable — noted)."""
    if leaf is None:
        return None
    path = choice_path(leaf)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        if notes is not None:
            notes.append(f"{CHOICE_FILE} nije čitljiv ({exc}) – izbor lokaliteta zanemaren.")
        return None
    if not isinstance(data, dict):
        if notes is not None:
            notes.append(f"{CHOICE_FILE} nema očekivani oblik – izbor lokaliteta zanemaren.")
        return None
    names = _names(data.get("lokalitet"))
    if not names:
        return None
    point = data.get("point") if isinstance(data.get("point"), dict) else {}
    return LocalityChoice(
        names=names,
        x=_number(point.get("x")),
        y=_number(point.get("y")),
        saved=str(data["saved"]) if data.get("saved") else None,
    )


def write_choice(leaf: Path, names: list[str], *, x: float | None = None,
                 y: float | None = None, items: list[dict] | None = None) -> Path:
    """Save the choice (the dashboard's *Spremi izbor*); an empty list deletes it."""
    path = choice_path(leaf)
    clean = _names(names)
    if not clean:
        path.unlink(missing_ok=True)
        return path
    payload = {
        "version": CHOICE_VERSION,
        "lokalitet": clean,
        "items": items or [],
        "point": {"x": x, "y": y},
        "saved": datetime.now().isoformat(timespec="seconds"),
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def _names(value) -> list[str]:
    """A list of names from a list or a hand-typed "A, B" string; deduplicated
    case- and accent-insensitively, order kept."""
    if isinstance(value, str):
        raw = re.split(r"[,;/]+", value)
    elif isinstance(value, list):
        raw = [v for v in value if isinstance(v, str)]
    else:
        return []
    out: list[str] = []
    seen: set[str] = set()
    for item in raw:
        name = " ".join(item.split())
        key = _fold(name)
        if name and key not in seen:
            seen.add(key)
            out.append(name)
    return out


def _fold(text: str) -> str:
    import unicodedata

    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).casefold()


def _number(value) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.replace(",", ".").strip())
        except ValueError:
            return None
    return None
