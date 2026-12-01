"""`cavedossier gui` — a local web dashboard over every stage.

A standard-library HTTP server on 127.0.0.1 serving one page (``static/``) and
a small JSON API. The page is the mockup of the future GUI; the API is what a
real front end would talk to, so it is shaped as the program's actual surface:
state, caves, the action catalog, jobs, and "open this in its own app".

Safety: it binds to localhost only, and every API call must carry the random
token baked into the page it served — so another web page open in the same
browser cannot drive it. Only catalog actions run (``catalog.py``), with argv
built from validated inputs and no shell.

Lifetime (prod, 2026-10-22): the Drive launcher starts the server without a
window, so it must also know when to stop. ``serve(state_file=…)`` records
``{url, port, pid, token, root}`` for the launcher to find a running server
(and reuse it instead of starting a second one); the page pings every minute,
and ``idle_minutes`` stops the server once no page has spoken for that long and
no job is running. ``POST /api/shutdown`` is the page's "Zatvori" button.
"""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from cave_dossier.core.paths import repo_root, workspace, workspace_root
from cave_dossier.gui import catalog, declination, gost, layouts, mapping, media
from cave_dossier.gui.jobs import JobManager, SequenceStep, cli_argv, script_argv
from cave_dossier.gui.state import Workspace, csurvey_exe, tools_dir

STATIC = Path(__file__).parent / "static"
_CONTENT_TYPES = {".html": "text/html", ".js": "text/javascript", ".css": "text/css",
                  ".svg": "image/svg+xml", ".png": "image/png"}

DEFAULT_PORT = 8765


class _Server(ThreadingHTTPServer):
    """No address reuse. ``http.server`` turns SO_REUSEADDR on, and on Windows
    that lets a second server bind a port that is already serving — both then
    "listen", the older one answers, and the next-free-port fallback in
    ``serve`` never triggers (found 2026-10-02 with two dashboards on 8790).
    SO_EXCLUSIVEADDRUSE makes the second bind fail as it should."""

    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self):
        import socket

        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class ApiError(Exception):
    def __init__(self, message: str, status: int = HTTPStatus.BAD_REQUEST) -> None:
        super().__init__(message)
        self.status = status


class App:
    """Everything the handler needs; one per server, easy to build in tests."""

    def __init__(self, ws: Workspace | None = None, jobs: JobManager | None = None,
                 token: str | None = None, opener=None, deleter=None) -> None:
        self.ws = ws or Workspace()
        log_dir = None
        try:
            log_dir = workspace("runs", "gui")
        except Exception:  # noqa: BLE001 — no workspace: jobs just are not logged
            pass
        self.jobs = jobs or JobManager(log_dir)
        self.token = token or secrets.token_urlsafe(16)
        self.opener = opener or _open_with_os
        self.deleter = deleter or media.recycle
        self.last_seen = time.monotonic()
        self.stop_requested = threading.Event()

    # ── lifetime ────────────────────────────────────────────────────
    def touch(self) -> None:
        """Every authorized API call: a page is still open."""
        self.last_seen = time.monotonic()

    def busy(self) -> bool:
        return any(job.running for job in self.jobs.list())

    def shutdown(self, body: dict) -> dict:
        """The page's "Zatvori". A running job would die with the server, so
        that needs ``force`` (the page asks first)."""
        if self.busy() and not body.get("force"):
            raise ApiError("Posao još traje – zaustavi ga ili potvrdi zatvaranje.",
                           HTTPStatus.CONFLICT)
        self.stop_requested.set()
        return {"ok": True}

    # ── actions ─────────────────────────────────────────────────────
    def run(self, body: dict) -> dict:
        action = catalog.BY_ID.get(str(body.get("action")))
        if action is None or action.tool == "manual":
            raise ApiError("Nepoznata radnja.")
        selected = body.get("options") or {}
        broj = _int_or_none(body.get("broj"))
        file = body.get("file") or None
        if action.file_kind:
            if broj is None:
                raise ApiError("Odaberi objekt (Redni broj).")
            allowed = self.ws.candidate_files(broj, action.file_kind)
            if file not in allowed:
                raise ApiError("Ta datoteka nije u mapi objekta ili nije za ovaj korak.")
        try:
            args = catalog.build_args(action, broj=broj, file=file,
                                      query=body.get("query"), selected=selected)
        except catalog.ActionError as exc:
            raise ApiError(str(exc)) from exc
        writes = catalog.is_write(action, selected)
        if writes and not body.get("confirmed"):
            raise ApiError(f"Potrebna potvrda: {writes}", HTTPStatus.CONFLICT)
        argv, display = self.argv_for(action, args)
        cwd = _safe_root()
        job = self.jobs.start(action.title, argv, display, cwd)
        return job.to_json()

    def recipe(self, body: dict) -> dict:
        """A ★ fast action: its steps as one sequence job. Each step is built
        exactly like a single run (catalog argv only); the writes of every
        step are confirmed together, and a ``queued`` step is dropped when the
        cave has nothing in the photo queue."""
        recipe = catalog.RECIPES_BY_ID.get(str(body.get("recipe")))
        if recipe is None:
            raise ApiError("Nepoznata brza radnja.")
        broj = _int_or_none(body.get("broj"))
        if broj is None:
            raise ApiError("Odaberi objekt (Redni broj).")
        skip = {int(i) for i in body.get("skip") or [] if str(i).isdigit()}
        queued = bool(self.ws.queue().get(broj))
        steps: list[SequenceStep] = []
        writes: list[str] = []
        for index, step in enumerate(recipe.steps):
            if index in skip or (step.when == "queued" and not queued):
                continue
            action = catalog.BY_ID[step.action]
            selected = dict(step.options)
            file = None
            if action.file_kind:
                candidates = self.ws.candidate_files(broj, action.file_kind)
                if not candidates:
                    raise ApiError(f"{action.title}: nema datoteke za taj korak.")
                file = candidates[0]
            try:
                args = catalog.build_args(action, broj=broj, file=file, selected=selected)
            except catalog.ActionError as exc:
                raise ApiError(f"{action.title}: {exc}") from exc
            argv, display = self.argv_for(action, args)
            steps.append(SequenceStep(action.title, argv, display, step.keep_going))
            what = catalog.is_write(action, selected)
            if what:
                writes.append(f"{action.title}: {what}")
        if not steps:
            raise ApiError("Nijedan korak nije odabran.")
        if writes and not body.get("confirmed"):
            raise ApiError("Potrebna potvrda: " + "; ".join(writes), HTTPStatus.CONFLICT)
        job = self.jobs.start_sequence(f"★ {recipe.title} · {broj}", steps, _safe_root())
        return job.to_json()

    def argv_for(self, action: catalog.Action, args: list[str]) -> tuple[list[str], str]:
        if action.tool == "cli":
            return cli_argv(args), "cavedossier " + _join(args)
        tools = tools_dir()
        if tools is None:
            raise ApiError("3N alati nisu pronađeni (nema stages/3N-nacrt/production/"
                           "tools, a CSX_TOOLS nije postavljen).")
        script = tools / action.tool
        if not script.is_file():
            raise ApiError(f"Nema skripte {script}.")
        return script_argv(script, args), f"python $T\\{action.tool} " + _join(args)

    # ── 3N mapping ──────────────────────────────────────────────────
    def mapping_api(self, verb: str, parts: list[str], body: dict | None = None) -> dict:
        """GET mapping-catalog · GET mapping-theme/<id> · GET mapping/<broj> ·
        POST mapping/<broj> {effective} · POST mapping/<broj>/reset (gui/mapping.py)."""
        tools = tools_dir()
        if tools is None:
            raise ApiError("3N alati nisu pronađeni (nema stages/3N-nacrt/production/"
                           "tools, a CSX_TOOLS nije postavljen).")
        try:
            if parts[0] == "mapping-catalog":
                return mapping.catalog(tools)
            if parts[0] == "mapping-theme":
                return mapping.theme_view(tools, parts[1])
            broj = _int(parts[1])
            if verb == "GET":
                return mapping.view(self.ws, broj, tools)
            if len(parts) == 3 and parts[2] == "reset":
                return mapping.reset(self.ws, broj, tools)
            return mapping.save(self.ws, broj, tools, (body or {}).get("effective"))
        except mapping.MappingError as exc:
            raise ApiError(str(exc)) from exc
        except OSError as exc:
            raise ApiError(f"Mapiranje: {exc}") from exc

    # ── 3N Deklinacija (project 0008) ───────────────────────────────
    def declination_api(self, verb: str, broj: int, body: dict | None = None) -> dict:
        """GET declination/<broj> · POST declination/<broj> {enabled, date,
        manual_value} (gui/declination.py)."""
        tools = tools_dir()
        if tools is None:
            raise ApiError("3N alati nisu pronađeni (nema stages/3N-nacrt/production/"
                           "tools, a CSX_TOOLS nije postavljen).")
        try:
            if verb == "GET":
                return declination.view(self.ws, broj, tools)
            return declination.save(self.ws, broj, tools, body or {})
        except declination.DeclinationError as exc:
            raise ApiError(str(exc)) from exc
        except OSError as exc:
            raise ApiError(f"Deklinacija: {exc}") from exc

    # ── 3N KORAK 3a layout menu ─────────────────────────────────────
    def layouts(self, query: dict) -> dict:
        """GET layouts?broj=&path= — the sheets KORAK 3a would offer (gui/layouts.py)."""
        broj = _int(query.get("broj"))
        path = str(query.get("path", ""))
        if path not in self.ws.candidate_files(broj, "postp"):
            raise ApiError("Nije _postp datoteka ovog objekta.", HTTPStatus.NOT_FOUND)
        tools = tools_dir()
        if tools is None:
            raise ApiError("3N alati nisu pronađeni (nema stages/3N-nacrt/production/"
                           "tools, a CSX_TOOLS nije postavljen).")
        try:
            return layouts.menu(tools, Path(path))
        except layouts.LayoutError as exc:
            raise ApiError(str(exc)) from exc

    # ── 3N KORAK 0 panel ────────────────────────────────────────────
    _csurvey_status: tuple[float, dict] | None = None

    def csurvey_status(self, query: dict) -> dict:
        """GET csurvey-status — the 3N panel's icons (tools' csurvey_status.py).
        Cached CSURVEY_STATUS_TTL s; `refresh=1` (sent after a job finishes)
        asks again. Fail-soft: no tools, a crash -> {} and the panel shows
        no icons."""
        now = time.monotonic()
        cached = self._csurvey_status
        if cached and query.get("refresh") != "1" and now - cached[0] < CSURVEY_STATUS_TTL:
            return cached[1]
        tools = tools_dir()
        script = tools / "csurvey_status.py" if tools else None
        data: dict = {}
        if script is not None and script.is_file():
            try:
                done = subprocess.run(
                    script_argv(script, []), capture_output=True, timeout=30,
                    encoding="utf-8", errors="replace", cwd=str(tools),
                    stdin=subprocess.DEVNULL,
                    env=dict(os.environ, PYTHONIOENCODING="utf-8"),
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
                lines = (done.stdout or "").strip().splitlines()
                data = json.loads(lines[-1]) if lines else {}
            except (OSError, subprocess.SubprocessError, ValueError):
                data = {}
        self._csurvey_status = (now, data)
        return data

    # ── 4G panel ────────────────────────────────────────────────────
    def geo_status(self) -> dict:
        """GET geo-status — the 4G 'JEDNOKRATNO' panel's chips. File checks
        only (gui/geo_status.py), so it is not cached."""
        from cave_dossier.gui import geo_status

        settings = self.ws.settings
        return geo_status.status(settings.geo_data_dir if settings else None)

    # ── 4G locality map (4G project 0001, T5) ───────────────────────
    # The map's data is made by `cavedossier geo map <broj>` (the [geo]
    # extra lives there, not in this stdlib server); the server only reads
    # its cached map.json + hillshade.png and the cave's lokalitet-objekt.json.
    _geo_locks: dict[int, threading.Lock] = {}

    @staticmethod
    def geo_map_dir(broj: int) -> Path:
        return workspace("runs", "geo", f"SB_{broj:04d}")

    def _cave_leaf(self, broj: int) -> Path | None:
        leaves = self.ws.cave_leaves(broj) or [
            c for c in self.ws.caves(force=True)[0] if c.broj == broj]
        return leaves[0].path if leaves else None

    def _choice_json(self, broj: int) -> dict | None:
        from cave_dossier.geo.locality_choice import read_choice

        choice = read_choice(self._cave_leaf(broj))
        if choice is None:
            return None
        return {"names": choice.names, "saved": choice.saved, "x": choice.x, "y": choice.y}

    def geo_map(self, broj: int) -> dict:
        """GET geo-map?broj=N — the cached map data (or null) and the cave's
        saved Lokalitet choice, read live from its leaf."""
        try:
            data = json.loads((self.geo_map_dir(broj) / "map.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = None
        return {"data": data, "choice": self._choice_json(broj),
                "has_leaf": self._cave_leaf(broj) is not None}

    def geo_map_build(self, body: dict) -> dict:
        """POST geo-map {broj, force?, offline?} — runs `geo map <broj> --json`
        (≈ 3 s from cache, ≈ 8 s fresh, longer if a DMV tile downloads)."""
        broj = _int(body.get("broj"))
        args = ["geo", "map", str(broj), "--json"]
        if body.get("force"):
            args.append("--force")
        if body.get("offline"):
            args.append("--offline")
        lock = self._geo_locks.setdefault(broj, threading.Lock())
        with lock:
            try:
                done = subprocess.run(
                    cli_argv(args), capture_output=True, timeout=GEO_MAP_TIMEOUT,
                    encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
                    env=dict(os.environ, PYTHONIOENCODING="utf-8"),
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            except (OSError, subprocess.SubprocessError) as exc:
                raise ApiError(f"Karta nije izrađena: {exc}") from exc
        lines = (done.stdout or "").strip().splitlines()
        try:
            data = json.loads(lines[-1]) if lines else None
        except ValueError:
            data = None
        if done.returncode != 0 or not isinstance(data, dict):
            tail = ((done.stderr or "") + (done.stdout or "")).strip().splitlines()[-3:]
            raise ApiError("Karta nije izrađena: " + (" · ".join(tail) or f"kod {done.returncode}"))
        return {"data": data, "choice": self._choice_json(broj),
                "has_leaf": self._cave_leaf(broj) is not None}

    def geo_hillshade(self, query: dict) -> bytes:
        broj = _int(query.get("broj"))
        return (self.geo_map_dir(broj) / "hillshade.png").read_bytes()

    def geo_lokalitet(self, body: dict) -> dict:
        """POST geo-lokalitet {broj, names, items?, point?} saves the operator's
        Lokalitet choice into the cave's leaf; {broj, reset: true} deletes it."""
        from cave_dossier.geo.locality_choice import write_choice

        broj = _int(body.get("broj"))
        leaf = self._cave_leaf(broj)
        if leaf is None:
            raise ApiError("Objekt nema svoju mapu (SB_…) – izbor se nema kamo spremiti.")
        names = [] if body.get("reset") else body.get("names") or []
        if not isinstance(names, list):
            raise ApiError("Neispravan popis imena.")
        point = body.get("point") if isinstance(body.get("point"), dict) else {}
        try:
            write_choice(leaf, [str(n) for n in names],
                         x=_float_or_none(point.get("x")), y=_float_or_none(point.get("y")),
                         items=body.get("items") if isinstance(body.get("items"), list) else None)
        except OSError as exc:
            raise ApiError(f"Izbor nije spremljen: {exc}") from exc
        return {"choice": self._choice_json(broj)}

    # ── photos ──────────────────────────────────────────────────────
    PHOTO_KINDS = {"photo", "photo_processed", "queued"}

    def thumb(self, query: dict) -> tuple[bytes, str]:
        item = self.ws.cave_file(_int(query.get("broj")), str(query.get("path", "")),
                                 self.PHOTO_KINDS | {"karta", "nacrt"})
        if item is None:
            raise ApiError("Nije fotografija ovog objekta.", HTTPStatus.NOT_FOUND)
        cache = None
        try:
            cache = workspace("runs", "gui", "thumbs")
        except Exception:  # noqa: BLE001
            pass
        return media.thumbnail(Path(item["path"]), cache, _int(query.get("w", "240")))

    def delete(self, body: dict) -> dict:
        """Photos only, only the current cave's, always recoverable (media.recycle)."""
        if not body.get("confirmed"):
            raise ApiError("Potrebna potvrda brisanja.", HTTPStatus.CONFLICT)
        item = self.ws.cave_file(_int(body.get("broj")), str(body.get("path", "")),
                                 self.PHOTO_KINDS)
        if item is None:
            raise ApiError("Briše se samo fotografija iz mape ovog objekta.",
                           HTTPStatus.FORBIDDEN)
        self.deleter(Path(item["path"]))
        return {"deleted": item["path"]}

    def doc(self, rel: str) -> dict:
        """A Markdown doc from the repo for the in-page viewer (dev only —
        prod has no repo, and says so)."""
        root = repo_root()
        if root is None:
            raise ApiError("Dokumentacija je dostupna samo u razvojnoj kopiji (repo).",
                           HTTPStatus.NOT_FOUND)
        target = (root / rel).resolve()
        if root.resolve() not in target.parents or target.suffix.lower() != ".md":
            raise ApiError("Samo .md datoteke iz repozitorija.", HTTPStatus.FORBIDDEN)
        if not target.is_file():
            raise ApiError(f"Nema {rel}.", HTTPStatus.NOT_FOUND)
        return {"path": target.relative_to(root.resolve()).as_posix(),
                "abs": str(target), "text": target.read_text(encoding="utf-8")}

    def dossier(self, broj: int) -> dict:
        s = self.ws.settings
        if s is None:
            raise ApiError("Postavke nisu učitane.")
        try:
            from cave_dossier.dossier import view_for_serial
        except ImportError as exc:
            raise ApiError(f"Dosje još nije dostupan na stranici ({exc}).") from exc
        view = view_for_serial(s, broj)
        if view is None:
            raise ApiError(f"Nijedan SB red nema Redni broj {broj}.", HTTPStatus.NOT_FOUND)
        return view

    def predaja(self, broj: int) -> dict:
        """6P: the last gate's plan — what the archivist reviews before the
        one click (predaja/plan.py). Read-only; the click itself is the
        ``deliver-apply`` catalog action, run as a job like every other."""
        s = self.ws.settings
        if s is None:
            raise ApiError("Postavke nisu učitane.")
        try:
            from cave_dossier.predaja.plan import build_plan
        except ImportError as exc:
            raise ApiError(f"Predaja nije dostupna ({exc}).") from exc
        return build_plan(s, broj).to_json()

    def gost_run(self, body: dict) -> dict:
        """A guest step as a job: catalog script argv or `cavedossier gost nacrt`.
        Local project folder only, so no write confirmation (gui/gost.py)."""
        try:
            action, args, title = gost.step_args(
                str(body.get("id", "")), str(body.get("step", "")),
                body.get("file") or None, body.get("layout"), bool(body.get("dry_run")))
        except gost.GostApiError as exc:
            raise ApiError(str(exc)) from exc
        if action is None:
            argv, display = cli_argv(args), "cavedossier " + _join(args)
        else:
            argv, display = self.argv_for(action, args)
        job = self.jobs.start(f"Gost · {title}", argv, display, _safe_root())
        return job.to_json()

    def gost_open(self, body: dict) -> dict:
        try:
            target = gost.owned_path(str(body.get("id", "")), str(body.get("path") or ""))
        except gost.GostApiError as exc:
            raise ApiError(str(exc)) from exc
        app = None
        if body.get("csurvey"):
            app = csurvey_exe(self.ws.drive_root)
            if app is None:
                raise ApiError("cSurvey nije pronađen (C:\\csurvey64 ili CSURVEY_DIR u .env).")
        ready = self.opener(target, app=app, reveal=bool(body.get("reveal")))
        return {"opened": str(target), "ready": bool(ready)}

    def open(self, body: dict) -> dict:
        what = body.get("what")
        target: Path | None = None
        app: Path | None = None
        reveal = bool(body.get("reveal"))
        if what == "sb":
            live = self.ws.summary().get("sb", {}).get("live")
            target = Path(live) if live else None
        elif what == "sb-reading":
            s = self.ws.settings
            target = s.sb_workbook_path if s else None
        elif what == "drive":
            target = self.ws.drive_dir(str(body.get("key")))
        elif what == "drive-root":
            target = self.ws.drive_root
        elif what == "workspace":
            target = workspace(str(body.get("key")))
            target.mkdir(parents=True, exist_ok=True)
        elif what == "readme":
            root = repo_root()
            target = (root / str(body.get("path"))) if root else None
        elif what in ("path", "csurvey"):
            target = Path(str(body.get("path") or ""))
            if what == "csurvey":
                app = csurvey_exe(self.ws.drive_root)
                if app is None:
                    raise ApiError("cSurvey nije pronađen (C:\\csurvey64 ili CSURVEY_DIR u .env).")
        else:
            raise ApiError("Nepoznato što otvoriti.")
        if target is None:
            raise ApiError("Putanja nije podešena (provjeri LOCAL_DRIVE_ROOT u .env).")
        if not self.ws.is_allowed(target):
            raise ApiError("Putanja je izvan Drivea i radnog prostora.", HTTPStatus.FORBIDDEN)
        if not target.exists():
            raise ApiError(f"Ne postoji: {target}", HTTPStatus.NOT_FOUND)
        ready = self.opener(target, app=app, reveal=reveal)
        return {"opened": str(target), "ready": bool(ready)}


# ── HTTP ────────────────────────────────────────────────────────────


def make_handler(app: App):
    class Handler(BaseHTTPRequestHandler):
        server_version = "CaveDossierGUI/0.1"

        def log_message(self, fmt, *args):  # quiet console; jobs have their own logs
            pass

        # -- plumbing --
        def _send(self, status: int, body: bytes, ctype: str) -> None:
            try:
                self.send_response(status)
                self.send_header("Content-Type", f"{ctype}; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
            except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
                # The browser left mid-reply (reload, closed tab); nobody to answer.
                self.close_connection = True

        def _json(self, data, status: int = HTTPStatus.OK) -> None:
            self._send(status, json.dumps(data, ensure_ascii=False).encode("utf-8"),
                       "application/json")

        def _body(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            if not length:
                return {}
            try:
                data = json.loads(self.rfile.read(length).decode("utf-8"))
            except (ValueError, UnicodeDecodeError) as exc:
                raise ApiError("Neispravan JSON.") from exc
            return data if isinstance(data, dict) else {}

        def _authorized(self) -> bool:
            return secrets.compare_digest(self.headers.get("X-Token", ""), app.token)

        # -- verbs --
        def do_GET(self):  # noqa: N802
            url = urlparse(self.path)
            if url.path in ("/", "/index.html"):
                html = (STATIC / "index.html").read_text(encoding="utf-8")
                html = html.replace("__TOKEN__", app.token)
                return self._send(HTTPStatus.OK, html.encode("utf-8"), "text/html")
            if url.path in ("/gost", "/gost.html"):
                html = (STATIC / "gost.html").read_text(encoding="utf-8")
                html = html.replace("__TOKEN__", app.token)
                return self._send(HTTPStatus.OK, html.encode("utf-8"), "text/html")
            if url.path.startswith("/static/"):
                name = url.path.removeprefix("/static/")
                path = (STATIC / name).resolve()
                if STATIC.resolve() not in path.parents or not path.is_file():
                    return self._json({"error": "nema"}, HTTPStatus.NOT_FOUND)
                ctype = _CONTENT_TYPES.get(path.suffix, "application/octet-stream")
                return self._send(HTTPStatus.OK, path.read_bytes(), ctype)
            if url.path == "/api/thumb":
                # An <img> cannot send a header, so this one GET takes the
                # token as a query parameter. It only ever serves the
                # current cave's photos (App.thumb).
                query = {k: v[-1] for k, v in parse_qs(url.query).items()}
                if not secrets.compare_digest(query.get("t", ""), app.token):
                    return self._json({"error": "Nedostaje token."}, HTTPStatus.FORBIDDEN)
                try:
                    data, ctype = app.thumb(query)
                except ApiError as exc:
                    return self._json({"error": str(exc)}, exc.status)
                except OSError as exc:
                    return self._json({"error": str(exc)}, HTTPStatus.NOT_FOUND)
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "private, max-age=300")
                self.end_headers()
                self.wfile.write(data)
                return None
            if url.path == "/api/geo-hillshade":
                # Leaflet's image overlay cannot send a header: token in the query, like thumb.
                query = {k: v[-1] for k, v in parse_qs(url.query).items()}
                if not secrets.compare_digest(query.get("t", ""), app.token):
                    return self._json({"error": "Nedostaje token."}, HTTPStatus.FORBIDDEN)
                try:
                    data = app.geo_hillshade(query)
                except (ApiError, OSError) as exc:
                    return self._json({"error": str(exc)}, HTTPStatus.NOT_FOUND)
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-cache")   # rebuilt in place by `geo map`
                self.end_headers()
                self.wfile.write(data)
                return None
            if url.path.startswith("/api/"):
                return self._api("GET", url)
            return self._json({"error": "nema"}, HTTPStatus.NOT_FOUND)

        def do_POST(self):  # noqa: N802
            url = urlparse(self.path)
            if url.path == "/api/gost-upload":
                return self._gost_upload(url)
            if url.path.startswith("/api/"):
                return self._api("POST", url)
            return self._json({"error": "nema"}, HTTPStatus.NOT_FOUND)

        def _gost_upload(self, url) -> None:
            """One dropped file as the raw request body (not JSON)."""
            if not self._authorized():
                return self._json({"error": "Nedostaje token."}, HTTPStatus.FORBIDDEN)
            app.touch()
            query = {k: v[-1] for k, v in parse_qs(url.query).items()}
            length = int(self.headers.get("Content-Length") or 0)
            if length > gost.MAX_UPLOAD:
                return self._json({"error": "Datoteka je prevelika."},
                                  HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            payload = self.rfile.read(length) if length else b""
            try:
                data = gost.upload(query.get("id", ""), query.get("name", ""), payload)
            except gost.GostApiError as exc:
                return self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            except OSError as exc:
                return self._json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)
            return self._json(data)

        def _api(self, verb: str, url) -> None:
            if not self._authorized():
                return self._json({"error": "Nedostaje token."}, HTTPStatus.FORBIDDEN)
            app.touch()
            query = {k: v[-1] for k, v in parse_qs(url.query).items()}
            parts = [p for p in url.path.split("/") if p][1:]  # drop "api"
            try:
                data = self._route(verb, parts, query)
            except ApiError as exc:
                return self._json({"error": str(exc)}, exc.status)
            except Exception as exc:  # noqa: BLE001 — the page shows it, the server lives on
                return self._json({"error": f"{type(exc).__name__}: {exc}"},
                                  HTTPStatus.INTERNAL_SERVER_ERROR)
            return self._json(data)

        def _route(self, verb: str, parts: list[str], query: dict):
            head = parts[0] if parts else ""
            if verb == "GET":
                if head == "state":
                    return app.ws.summary()
                if head == "catalog":
                    return catalog.catalog_json()
                if head == "caves":
                    force = query.get("refresh") == "1"
                    caves, unprefixed = app.ws.caves(force=force)
                    queue = app.ws.queue(force=force)
                    return {"caves": [c.to_json() for c in caves], "unprefixed": unprefixed,
                            "queue": {str(k): len(v) for k, v in queue.items()}}
                if head == "cave" and len(parts) == 2:
                    return app.ws.cave_view(_int(parts[1]))
                if head == "sb-index":
                    return app.ws.sb_index()
                if head == "doc":
                    return app.doc(str(query.get("path", "")))
                if head == "dossier" and len(parts) == 2:
                    return app.dossier(_int(parts[1]))
                if head == "predaja" and len(parts) == 2:
                    return json.loads(json.dumps(app.predaja(_int(parts[1])), default=str))
                if head == "files":
                    return {"files": app.ws.candidate_files(_int(query.get("broj")),
                                                            query.get("kind", ""))}
                if head == "layouts":
                    return app.layouts(query)
                if head == "csurvey-status":
                    return app.csurvey_status(query)
                if head == "geo-status":
                    return app.geo_status()
                if head == "geo-map":
                    return app.geo_map(_int(query.get("broj")))
                if head == "mapping-catalog" or (head in ("mapping", "mapping-theme") and len(parts) == 2):
                    return app.mapping_api("GET", parts)
                if head == "declination" and len(parts) == 2:
                    return app.declination_api("GET", _int(parts[1]))
                if head == "gost-declination":
                    try:
                        return gost.declination_api(query.get("id", ""))
                    except gost.GostApiError as exc:
                        raise ApiError(str(exc)) from exc
                if head == "societies":
                    from cave_dossier.core import societies
                    return societies.registry().to_json()
                if head == "gost":
                    return gost.page_json()
                if head in ("gost-mapping", "gost-layouts"):
                    try:
                        if head == "gost-layouts":
                            return gost.layout_menu(query.get("id", ""), query.get("path", ""))
                        return gost.mapping_api(query.get("id", ""))
                    except gost.GostApiError as exc:
                        raise ApiError(str(exc)) from exc
                if head == "gost-project":
                    try:
                        return gost.view(query.get("id", ""))
                    except gost.GostApiError as exc:
                        raise ApiError(str(exc), HTTPStatus.NOT_FOUND) from exc
                if head == "jobs":
                    return {"jobs": [j.to_json(since=10**9) for j in app.jobs.list()]}
                if head == "job" and len(parts) == 2:
                    job = _job(parts[1])
                    return job.to_json(since=_int(query.get("since", "0")))
            if verb == "POST":
                body = self._body()
                if head == "ping":
                    return {"ok": True, "busy": app.busy()}
                if head == "shutdown":
                    return app.shutdown(body)
                if head == "run":
                    return app.run(body)
                if head == "gost-mapping":
                    try:
                        return gost.mapping_api(query.get("id", ""), body.get("effective"),
                                                reset=query.get("reset") == "1",
                                                save=query.get("reset") != "1")
                    except gost.GostApiError as exc:
                        raise ApiError(str(exc)) from exc
                if head in ("gost-new", "gost-save"):
                    try:
                        if head == "gost-new":
                            return gost.create(str(body.get("name", "")))
                        return gost.save(str(body.get("id", "")), body.get("data") or {})
                    except gost.GostApiError as exc:
                        raise ApiError(str(exc)) from exc
                if head == "gost-run":
                    return app.gost_run(body)
                if head == "gost-open":
                    return app.gost_open(body)
                if head == "recipe":
                    return app.recipe(body)
                if head == "open":
                    return app.open(body)
                if head == "delete":
                    try:
                        return app.delete(body)
                    except OSError as exc:
                        raise ApiError(str(exc)) from exc
                if head == "mapping" and len(parts) in (2, 3):
                    return app.mapping_api("POST", parts, body)
                if head == "declination" and len(parts) == 2:
                    return app.declination_api("POST", _int(parts[1]), body)
                if head == "gost-declination":
                    try:
                        return gost.declination_api(query.get("id", ""), body)
                    except gost.GostApiError as exc:
                        raise ApiError(str(exc)) from exc
                if head == "geo-map":
                    return app.geo_map_build(body)
                if head == "geo-lokalitet":
                    return app.geo_lokalitet(body)
                if head == "refresh":
                    app.ws.refresh()
                    return {"ok": True}
                if head == "job" and len(parts) == 3:
                    job = _job(parts[1])
                    if parts[2] == "input":
                        if not job.send(str(body.get("line", ""))):
                            raise ApiError("Program više ne čeka unos.")
                        return {"ok": True}
                    if parts[2] == "kill":
                        job.kill()
                        return {"ok": True}
            raise ApiError("Nepoznat zahtjev.", HTTPStatus.NOT_FOUND)

    def _job(raw: str):
        job = app.jobs.get(_int(raw))
        if job is None:
            raise ApiError("Nema tog posla.", HTTPStatus.NOT_FOUND)
        return job

    return Handler


def serve(port: int = DEFAULT_PORT, open_browser: bool = True,
          state_file: Path | None = None, idle_minutes: float | None = None,
          page: str = "") -> int:
    """``page="gost"`` opens the guest page (/gost) instead of the dashboard."""
    app = App()
    server = None
    for candidate in range(port, port + 20):
        try:
            server = _Server(("127.0.0.1", candidate), make_handler(app))
            break
        except OSError:
            continue
    if server is None:
        print(f"ERROR: nijedan port od {port} do {port + 19} nije slobodan.", file=sys.stderr)
        return 99
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"Nadzorna ploča: {url}")
    print("Zaustavi s Ctrl+C.")
    if state_file is not None:
        write_state(state_file, app, url)
    idle_seconds = idle_minutes * 60 if idle_minutes else None
    threading.Thread(target=watchdog, args=(server, app, idle_seconds),
                     daemon=True, name="gui-watchdog").start()
    if open_browser:
        webbrowser.open(url + page)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nZaustavljeno.")
    finally:
        server.server_close()
        if state_file is not None:
            clear_state(state_file)
    return 0


def watchdog(server, app: App, idle_seconds: float | None, tick: float = 15.0) -> str:
    """Stop ``server`` on the page's request, or after ``idle_seconds`` with no
    page and no running job. Returns why (for the log and the tests)."""
    while True:
        if app.stop_requested.wait(tick):
            reason = "zatvoreno sa stranice"
            break
        if (idle_seconds is not None and not app.busy()
                and time.monotonic() - app.last_seen >= idle_seconds):
            reason = f"nijedna stranica nije otvorena {idle_seconds / 60:g} min"
            break
    print(f"Zaustavljam: {reason}.")
    server.shutdown()
    return reason


def write_state(state_file: Path, app: App, url: str) -> None:
    """What the launcher needs to reuse this server, or to stop it (the token)
    when a newer version is installed. Per-user file, beside the install."""
    data = {"url": url, "port": int(url.rsplit(":", 1)[1].strip("/")), "pid": os.getpid(),
            "token": app.token, "root": str(_safe_root()), "started": time.time()}
    try:
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except OSError as exc:  # the server still works; the launcher just starts another
        print(f"UPOZORENJE: ne mogu zapisati {state_file}: {exc}", file=sys.stderr)


def clear_state(state_file: Path) -> None:
    """Remove the state file, but only our own: a newer server may own it now."""
    try:
        data = json.loads(state_file.read_text(encoding="utf-8"))
        if data.get("pid") == os.getpid():
            state_file.unlink()
    except (OSError, ValueError):
        pass


# ── helpers ─────────────────────────────────────────────────────────


# s; how long the 3N KORAK 0 panel's icons are reused before asking again.
CSURVEY_STATUS_TTL = 30.0
# `geo map` may download a DMV tile (~34 MB) on a cave outside the prefetched set.
GEO_MAP_TIMEOUT = 300.0

# How long an "open in cSurvey" request waits for cSurvey's window. A big
# survey on a slow laptop takes ~20-40 s; past this the page stops showing
# "loading" and says cSurvey is still starting.
APP_WINDOW_TIMEOUT = 120.0


def _wait_for_window(proc: subprocess.Popen, timeout: float = APP_WINDOW_TIMEOUT) -> bool:
    """True once `proc` shows a visible top-level window. cSurvey has no splash
    screen, so its first window is the main one, up after the survey has loaded.
    False on timeout, if the process exits first, or off Windows (no way to tell)."""
    if os.name != "nt":
        return False
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    found = []
    proto = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def each(hwnd, _lparam):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == proc.pid and user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd):
            found.append(hwnd)
            return False
        return True

    callback = proto(each)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            return False
        user32.EnumWindows(callback, 0)
        if found:
            return True
        time.sleep(0.25)
    return False


def _open_with_os(target: Path, app: Path | None = None, reveal: bool = False) -> bool:
    """Open `target`; with `app` (cSurvey), wait until its window is up so the
    page can show "loading" meanwhile. Returns whether the window was seen."""
    if app is not None:
        # cSurvey lowercases a bare filename argument (cCommandLineParameters.vb:142)
        # and Drive's .shortcut-targets-by-id\<ID>\… paths stop resolving once the
        # ID is lowercased; the value of filename=… keeps its case.
        proc = subprocess.Popen([str(app), f"filename={target}"], close_fds=True)
        return _wait_for_window(proc)
    if os.name == "nt":
        if reveal:
            # A list argv would quote the whole "/select,G:\My Drive\…" token,
            # which explorer can't parse – it falls back to Documents. Only the
            # path may be quoted, so the command line is built by hand.
            subprocess.Popen(f'explorer /select,"{os.path.normpath(target)}"')
        else:
            os.startfile(str(target))  # noqa: S606 — the whole point: open in its app
        return True
    opener = "open" if sys.platform == "darwin" else "xdg-open"
    subprocess.Popen([opener, str(target.parent if reveal else target)])
    return True


def _join(args: list[str]) -> str:
    """How the terminal would spell it — PowerShell-friendly double quotes."""
    return " ".join(f'"{a}"' if (" " in a or not a) else a for a in args)


def _int(raw) -> int:
    try:
        return int(str(raw))
    except (TypeError, ValueError) as exc:
        raise ApiError(f"Očekujem broj, a ne '{raw}'.") from exc


def _float_or_none(raw) -> float | None:
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _int_or_none(raw) -> int | None:
    return None if raw in (None, "") else _int(raw)


def _safe_root() -> Path:
    try:
        return workspace_root()
    except Exception:  # noqa: BLE001
        return Path.cwd()


__all__ = ["App", "make_handler", "serve", "watchdog", "write_state", "clear_state",
           "DEFAULT_PORT"]
