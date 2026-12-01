"""The 3N Deklinacija page: draw a cave's nacrt in geographic north (project 0008).

The work belongs to 3N's ``declination.py`` (beside the other tools): it
computes the declination offline (WMM), reads and writes the cave's
``deklinacija-objekt.json`` and switches a survey file between magnetic (Nm)
and geographic (Ng) north. Like ``gui/mapping.py`` this module loads that
tool by path instead of copying its rules, so the page, KORAK 2 and KORAK 3a
agree on what the setting and a file's state are.

The page shows the tick box, the date (prefilled from the newest survey's
sessions; editable), where the coordinates come from (SB X/Y HTRS, a guest
project's typed X/Y, else the centre of Croatia), the value it computes, and
every survey file's state. Saving writes only the setting file. Turning a
``_postp`` that already exists is the catalog's ``3n-dekl-apply`` /
``3n-dekl-off`` action (a job, it recalculates in cSurvey).

``workflow_state`` feeds ``workflow.py``: when the newest ``_postp`` or
``_postp_resolved`` disagrees with the setting, the 3N steps after it are
stale (C6 – the files' own state is the truth, never mtimes).
"""

from __future__ import annotations

from pathlib import Path

from cave_dossier.gui import mapping

SURVEY_KINDS = ("raw", "prep", "postp", "resolved")
KIND_HR = {"raw": "izvoz", "prep": "_prep", "postp": "_postp", "resolved": "_postp_resolved"}


class DeclinationError(Exception):
    """A message the page shows as it is."""


def _tool(tools: Path):
    try:
        return mapping._module(tools, "declination.py")
    except mapping.MappingError as exc:
        raise DeclinationError(str(exc)) from exc


def sb_coords(ws, broj: int) -> dict | None:
    """The cave's SB X/Y HTRS as a setting's `coords`, or None."""
    for row in ws.sb_index().get("rows", []):
        if row["broj"] == broj and row.get("x") and row.get("y"):
            return {"src": "SB", "x": row["x"], "y": row["y"]}
    return None


def _surveys(files: list[dict]) -> list[dict]:
    out = [f for f in files if f.get("kind") in SURVEY_KINDS
           and f["name"].lower().endswith((".csx", ".csz"))]
    return sorted(out, key=lambda f: f["modified"], reverse=True)


def _file_row(dec, f: dict) -> dict:
    row = {"name": f["name"], "path": f["path"], "kind": f["kind"],
           "kind_hr": KIND_HR.get(f["kind"], f["kind"]), "modified": f["modified"]}
    try:
        root, _ = dec.load_root(f["path"])
        state = dec.file_state(root)
        row.update(label=dec.north_label(root), north=state["north"],
                   sessions=state["sessions"], gps=state["gps"],
                   problem=dec.geometry_problem(root) if state["north"] == "Ng"
                   and f["kind"] in ("postp", "resolved") else None)
    except Exception as exc:  # noqa: BLE001 — an unreadable file is a row, not an error
        row.update(label="?", north=None, sessions=[], gps=False,
                   problem=f"ne mogu pročitati ({type(exc).__name__})")
    return row


def view_folder(folder: Path | None, files: list[dict], coords: dict | None,
                tools: Path, label: str) -> dict:
    """The page's view of one cave folder (SB leaf or guest project)."""
    dec = _tool(tools)
    notes: list[str] = []
    setting = (dec.load_setting(str(folder), notes) if folder
               else {"enabled": False, "date": None, "coords": None, "path": None})
    rows = [_file_row(dec, f) for f in _surveys(files)]
    newest = next((r for r in rows if r["sessions"]), None)
    session_dates = sorted({s["date"] for s in (newest or {}).get("sessions", []) if s["date"]})
    out = {
        "label": label, "folder": str(folder) if folder else None,
        "enabled": bool(setting["enabled"]),
        "date": setting["date"].isoformat() if setting.get("date") else None,
        "manual_value": setting.get("manual_value"),
        "setting_path": setting.get("path"),
        "session_dates": session_dates,
        "coords": coords, "coords_text": None,
        "computed": [], "can_apply": False,
        "files": rows, "notes": notes,
        "defaults": dec.defaults(),
    }
    if newest is not None:
        try:
            root, _ = dec.load_root(newest["path"])
            p = dec.plan(root, date=setting.get("date"), coords=coords,
                         value=setting.get("manual_value"))
            out.update(computed=p["sessions"], coords_text=p["coords"],
                       can_apply=p["values"] is not None and not newest["gps"])
            notes.extend(p["notes"])
        except Exception as exc:  # noqa: BLE001
            notes.append(f"Izračun nije uspio: {exc}")
    else:
        where = dec.coords_from(coords) if coords else None
        out["coords_text"] = where[2] if where else "zadana točka (sredina Hrvatske)"
    want = "Ng" if out["enabled"] else "Nm"
    out["stale_files"] = [r["name"] for r in rows
                          if r["kind"] in ("postp", "resolved") and r["north"] not in (None, want)]
    return out


def view(ws, broj: int, tools: Path) -> dict:
    detail = ws.cave_detail(broj)
    leaf = Path(detail["leaves"][0]["path"]) if detail["leaves"] else None
    return view_folder(leaf, detail["files"], sb_coords(ws, broj), tools, f"SB {broj}")


def save_folder(folder: Path | None, coords: dict | None, tools: Path, body: dict) -> str:
    """Write the folder's deklinacija-objekt.json from the page's form."""
    if folder is None:
        raise DeclinationError("Objekt nema mapu – napravi je prvo (Priprema).")
    dec = _tool(tools)
    body = body if isinstance(body, dict) else {}
    date = None
    if body.get("date"):
        date = dec.parse_date(str(body["date"]))
        problem = dec.date_problem(date)
        if problem:
            raise DeclinationError(f"Datum: {problem}.")
    manual = body.get("manual_value")
    if manual not in (None, ""):
        try:
            manual = float(str(manual).replace(",", "."))
        except ValueError as exc:
            raise DeclinationError("Ručna vrijednost mora biti broj stupnjeva (npr. 4,35).") from exc
        if not -30 <= manual <= 30:
            raise DeclinationError("Ručna vrijednost izvan razumnog raspona (−30…30°).")
    else:
        manual = None
    value = model = None
    if coords and date:
        where = dec.coords_from(coords)
        if where:
            try:
                value, model = dec.compute(where[0], where[1], date)
            except dec.DeclinationError:
                pass
    return dec.save_setting(str(folder), bool(body.get("enabled")), date=date,
                            coords=coords, manual_value=manual, value=value, model=model)


def save(ws, broj: int, tools: Path, body: dict) -> dict:
    detail = ws.cave_detail(broj)
    leaf = Path(detail["leaves"][0]["path"]) if detail["leaves"] else None
    save_folder(leaf, sb_coords(ws, broj), tools, body)
    return view(ws, broj, tools)


def workflow_state(leaf: str | None, files: list[dict], tools: Path | None) -> dict | None:
    """{enabled, postp, resolved} – the setting and the newest file of each
    step (`Ng`/`Nm`), for workflow.py's staleness. None when unknowable."""
    if tools is None or leaf is None:
        return None
    try:
        dec = _tool(tools)
        setting = dec.load_setting(leaf)
        out = {"enabled": bool(setting["enabled"]), "postp": None, "resolved": None,
               "postp_name": None, "resolved_name": None}
        for kind in ("postp", "resolved"):
            newest = next((f for f in _surveys(files) if f["kind"] == kind), None)
            if newest is not None:
                root, _ = dec.load_root(newest["path"])
                out[kind] = dec.file_state(root)["north"]
                out[kind + "_name"] = newest["name"]
        return out
    except Exception:  # noqa: BLE001 — the workflow page must always draw
        return None
