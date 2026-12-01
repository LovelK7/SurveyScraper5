"""`cavedossier gui`: the catalog, the workspace reader, jobs and the HTTP surface."""

from __future__ import annotations

import dataclasses
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from cave_dossier.cli import build_parser
from cave_dossier.gui import catalog, layouts
from cave_dossier.gui.jobs import JobManager
from cave_dossier.gui.server import App, make_handler
from cave_dossier.gui import workflow
from cave_dossier.gui.server import _Server
from cave_dossier.gui.state import Workspace, classify, sb_versions, tools_dir


# ── catalog ─────────────────────────────────────────────────────────


def _everything_ticked(action: catalog.Action) -> dict:
    selected: dict = {}
    for option in action.options:
        if option.kind == "flag":
            selected[option.flag] = True
        elif option.kind == "int":
            selected[option.flag] = "3"
        elif option.kind == "choice":
            selected[option.flag] = option.choices[-1]
        else:
            selected[option.flag] = "Lovel Kukuljan"
    return selected


@pytest.mark.parametrize("action", [a for a in catalog.ACTIONS if a.tool == "cli"],
                         ids=lambda a: a.id)
def test_every_cli_action_parses(action):
    """A catalog entry the real parser rejects would be a dead button."""
    for selected in ({}, _everything_ticked(action)):
        args = catalog.build_args(action, broj=1220, query="Hrđava", selected=selected)
        build_parser().parse_args(args)


def test_every_script_action_names_a_real_tool():
    tools = tools_dir()
    assert tools is not None, "dev checkout should find stages/3N-nacrt/production/tools"
    for action in catalog.ACTIONS:
        if action.tool not in ("cli", "manual"):
            assert (tools / action.tool).is_file(), action.id
            # A per-cave script picks its file; the per-machine ones (KORAK 0)
            # take none — but a {file} token without a file_kind is unguarded.
            if any("{file}" in a for a in action.args):
                assert action.file_kind, f"{action.id}: {{file}} needs a file_kind"


def test_catalog_ids_unique_and_stages_known():
    ids = [a.id for a in catalog.ACTIONS]
    assert len(ids) == len(set(ids))
    labels = {s.label for s in catalog.STAGES}
    assert {a.stage for a in catalog.ACTIONS} <= labels


def test_write_detection():
    by = catalog.BY_ID
    assert catalog.is_write(by["karta"], {}) is not None
    assert catalog.is_write(by["sb-stats"], {}) is None
    # a safe flag turns a writer into a dry run
    assert catalog.is_write(by["photos-process"], {"--dry-run": True}) is None
    assert catalog.is_write(by["3n-k3c"], {"--local": True}) is None
    # an unsafe flag turns a reader into a writer
    assert catalog.is_write(by["intake-map"], {}) is None
    assert "preimenuje" in catalog.is_write(by["intake-map"], {"--apply": True})


def test_build_args_validation():
    by = catalog.BY_ID
    with pytest.raises(catalog.ActionError):
        catalog.build_args(by["karta"])  # no broj
    with pytest.raises(catalog.ActionError):
        catalog.build_args(by["sb-audit-authors"], selected={"--limit": "abc"})
    with pytest.raises(catalog.ActionError):
        catalog.build_args(by["3n-k1"], broj=1)  # no file
    assert catalog.build_args(by["3n-k3a"], file="a b.csx",
                              selected={"--layout": "2", "--force": True}) == \
        ["a b.csx", "--force", "--layout", "2"]


# ── workspace ───────────────────────────────────────────────────────


@pytest.mark.parametrize("name,kind", [
    ("Hrđava_špilja-1s.csx", "raw"),
    ("Hrđava_špilja-1s_prep.csx", "prep"),
    ("Hrđava_špilja-1s_postp.csx", "postp"),
    ("Hrđava_špilja-1s_postp_resolved.csx", "resolved"),
    ("Hrđava_špilja-1s_postp_backup.csx", "backup"),
    # names from before 2026-10-04, still on the Drive
    ("Hrđava_špilja-1s_pp.csx", "prep"),
    ("Hrđava_špilja-1s_pp_lt.csx", "postp"),
    ("Hrđava_špilja-1s_pp_lt_fin.csx", "resolved"),
    ("x_plan.pdf", "plan"),
    ("x_profile.pdf", "profile"),
    ("x_dimenzije.json", "dimenzije"),
    ("SB_1220_nacrt.pdf", "nacrt"),
    ("SB_1220_sastavnica.pdf", "sastavnica"),
    ("SB_1220_OSZ.docx", "osz"),
    ("295_stari_2026-09-01.docx", "doc"),
    ("SB_1249_Nožata jama_DGrozić_1.jpg", "photo_processed"),
    ("20250618_134630.jpg", "photo"),
    ("Nožata tlocrt.pdf", "pdf"),
    ("Nozata_2025.zip", "zip"),
])
def test_classify(name, kind):
    assert classify(Path(name), 1220) == kind


@pytest.fixture()
def drive(tmp_path: Path, settings):
    """A fake Drive: two SB versions, an intake tree, one map excerpt."""
    root = tmp_path / "Speleo baza SUE"
    intake = root / "!!!Digitalizacija" / "!Za digitalizirat"
    leaf = intake / "!!Grupa" / "SB_1220_Hrđava špilja_Flavio"
    leaf.mkdir(parents=True)
    for name in ("a.csx", "a_prep.csx", "a_postp.csx","SB_1220_OSZ.docx", "desktop.ini"):
        (leaf / name).write_text("x", encoding="utf-8")
    (intake / "Neimenovana mapa").mkdir()
    (intake / "Neimenovana mapa" / "f.txt").write_text("x", encoding="utf-8")
    (intake / "primjeri").mkdir()
    (root / "!Speleo_baza_SUE_v2.4.xlsm").write_text("x", encoding="utf-8")
    (root / "!Speleo_baza_SUE_v3.0.xlsm").write_text("x", encoding="utf-8")
    (root / "!!Isječci karte").mkdir()
    (root / "!!Isječci karte" / "SB_1220.png").write_bytes(b"png")
    ws_settings = dataclasses.replace(
        settings, local_drive_root=root,
        archive_dirs={"intake_dir": "!!!Digitalizacija/!Za digitalizirat",
                      "map_excerpts_dir": "!!Isječci karte"},
        intake_ignore_folders=["primjeri"],
    )
    return Workspace(ws_settings), root, leaf


def test_sb_versions_newest_first(drive):
    _, root, _ = drive
    assert [v["name"] for v in sb_versions(root)] == [
        "!Speleo_baza_SUE_v3.0.xlsm", "!Speleo_baza_SUE_v2.4.xlsm"]


def test_caves_and_detail(drive):
    ws, _, leaf = drive
    caves, unprefixed = ws.caves()
    assert [(c.broj, c.name, c.group) for c in caves] == [(1220, "Hrđava špilja_Flavio", "!!Grupa")]
    assert unprefixed == ["Neimenovana mapa"]  # primjeri is ignored, not listed
    detail = ws.cave_detail(1220)
    kinds = sorted(f["kind"] for f in detail["files"])
    assert kinds == ["osz", "postp", "prep", "raw"]  # desktop.ini skipped
    assert detail["karta"]["exists"] is True
    assert ws.candidate_files(1220, "postp") == [str(leaf / "a_postp.csx")]
    assert ws.cave_detail(9999)["leaves"] == []


def test_path_guard(drive, tmp_path):
    ws, root, leaf = drive
    assert ws.is_allowed(leaf / "a.csx")
    outside = tmp_path / "outside.txt"  # beside the fake Drive, not in it
    outside.write_text("x", encoding="utf-8")
    assert not ws.is_allowed(outside)


# ── jobs ────────────────────────────────────────────────────────────


def _wait(job, timeout=15.0):
    end = time.time() + timeout
    while job.running and time.time() < end:
        time.sleep(0.05)
    assert not job.running


def test_job_output_and_stdin(tmp_path):
    jobs = JobManager(tmp_path / "logs")
    script = "print('pitanje?', flush=True); x = input(); print('odgovor:', x)"
    job = jobs.start("test", [sys.executable, "-c", script], "test", tmp_path)
    end = time.time() + 15
    while "pitanje?" not in job.output()[0] and time.time() < end:
        time.sleep(0.05)
    assert job.send("SVE")
    _wait(job)
    text, offset = job.output()
    assert "odgovor: SVE" in text and job.returncode == 0
    assert job.output(offset) == ("", offset)
    assert "odgovor: SVE" in job.log_path.read_text(encoding="utf-8")


def test_job_kill(tmp_path):
    jobs = JobManager(None)
    job = jobs.start("spava", [sys.executable, "-c", "import time; time.sleep(60)"], "x", tmp_path)
    job.kill()
    _wait(job)
    assert job.returncode not in (None, 0)


# ── HTTP ────────────────────────────────────────────────────────────


@pytest.fixture()
def server(drive):
    ws, root, leaf = drive
    opened: list = []
    app = App(ws=ws, jobs=JobManager(None), token="t0k",
              opener=lambda target, app=None, reveal=False: opened.append(target),
              deleter=lambda target: target.unlink())  # never the real Recycle Bin
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(app))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}", opened, leaf
    httpd.shutdown()
    httpd.server_close()


def _call(base, path, body=None, token="t0k"):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(base + path, data=data, headers={
        "X-Token": token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as res:
            return res.status, json.loads(res.read())
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read())


def test_page_carries_token(server):
    base, _, _ = server
    with urllib.request.urlopen(base + "/", timeout=10) as res:
        assert 'CD_TOKEN = "t0k"' in res.read().decode()
    with urllib.request.urlopen(base + "/static/app.js", timeout=10) as res:
        assert res.status == 200


def test_help_texts_cover_every_question_mark():
    """Every "?" on the page has its text in help.js, every stage tab and fast
    action has one, and the Croatian uses the en dash only."""
    import re

    static = Path(catalog.__file__).parent / "static"
    help_js = (static / "help.js").read_text(encoding="utf-8")
    keys = set(re.findall(r'^  "([^"]+)": \{', help_js, flags=re.M))
    used = set()
    for name in ("app.js", "mapping.js", "geomap.js"):
        used |= set(re.findall(r'helpBtn\("([^"]+)"[,)]', (static / name).read_text(encoding="utf-8")))
    assert used and used <= keys, used - keys
    assert {s.label for s in catalog.STAGES} <= keys
    assert {"recipe:" + r.id for r in catalog.RECIPES} <= keys
    assert "—" not in help_js
    assert '<script src="/static/help.js">' in (static / "index.html").read_text(encoding="utf-8")


def test_api_needs_token(server):
    base, _, _ = server
    assert _call(base, "/api/state", token="wrong")[0] == 403


def test_api_caves_and_catalog(server):
    base, _, _ = server
    status, data = _call(base, "/api/caves")
    assert status == 200 and data["caves"][0]["broj"] == 1220
    status, data = _call(base, "/api/catalog")
    assert status == 200 and any(a["id"] == "3n-k3a" for a in data["actions"])


def test_api_societies_serves_the_searchable_registry(server):
    base, _, _ = server
    status, data = _call(base, "/api/societies")
    assert status == 200 and data["conflicts"] == {}
    rows = {r["name"]: r for r in data["societies"]}
    jakov = rows["SS PD Sv. Jakov"]
    assert jakov["short"] == "SS Sv. JB" and jakov["curated"]
    # the page searches a folded key, so the OSZ's wrong "SO" spelling finds it too
    assert "sosvjakovbitelic" in jakov["search"]
    # curated first, then the CroSpeleo-only organisations
    curated = [r["curated"] for r in data["societies"]]
    assert curated == sorted(curated, reverse=True)


def test_run_refuses_unconfirmed_write_and_foreign_file(server):
    base, _, _ = server
    status, data = _call(base, "/api/run", {"action": "karta", "broj": 1220})
    assert status == 409 and "potvrda" in data["error"]
    status, _ = _call(base, "/api/run", {"action": "3n-inspect", "broj": 1220,
                                         "file": sys.executable})
    assert status == 400
    status, _ = _call(base, "/api/run", {"action": "nope"})
    assert status == 400


def test_open_guarded(server, tmp_path):
    base, opened, leaf = server
    outside = tmp_path / "outside.txt"
    outside.write_text("x", encoding="utf-8")
    assert _call(base, "/api/open", {"what": "path", "path": str(leaf)})[0] == 200
    assert _call(base, "/api/open", {"what": "path", "path": str(outside)})[0] == 403
    assert _call(base, "/api/open", {"what": "sb"})[0] in (200, 400)
    assert opened[0] == leaf


def test_thumb_serves_only_the_caves_photos(server):
    base, _, leaf = server
    photo = leaf / "SB_1220_Hrđava špilja_LKukuljan_1.jpg"
    photo.write_bytes(bytes([0xFF, 0xD8]) + b"not-really-a-jpeg")  # Pillow fails -> original bytes
    query = urllib.parse.urlencode({"broj": 1220, "path": str(photo), "w": 240})
    with urllib.request.urlopen(f"{base}/api/thumb?{query}&t=t0k", timeout=10) as res:
        assert res.status == 200 and res.read().startswith(bytes([0xFF, 0xD8]))
    with pytest.raises(urllib.error.HTTPError) as err:
        urllib.request.urlopen(f"{base}/api/thumb?{query}&t=wrong", timeout=10)
    assert err.value.code == 403
    other = urllib.parse.urlencode({"broj": 1220, "path": str(leaf / "a.csx")})
    with pytest.raises(urllib.error.HTTPError) as err:
        urllib.request.urlopen(f"{base}/api/thumb?{other}&t=t0k", timeout=10)
    assert err.value.code == 404


def test_delete_photos_only_and_only_confirmed(server):
    base, _, leaf = server
    photo = leaf / "IMG_0001.jpg"
    photo.write_bytes(b"x")
    assert _call(base, "/api/delete", {"broj": 1220, "path": str(photo)})[0] == 409
    assert _call(base, "/api/delete", {"broj": 1220, "path": str(leaf / "a.csx"),
                                       "confirmed": True})[0] == 403
    assert (leaf / "a.csx").exists()
    status, data = _call(base, "/api/delete", {"broj": 1220, "path": str(photo), "confirmed": True})
    assert status == 200 and not photo.exists()


def test_cave_view_carries_workflow_and_locks(server):
    base, _, leaf = server
    (leaf / "~$_1220_OSZ.docx").write_text("lock", encoding="utf-8")
    status, data = _call(base, "/api/cave/1220")
    assert status == 200
    assert data["locks"] == ["~$_1220_OSZ.docx"]
    assert all(not f["name"].startswith("~$") for f in data["files"])
    ids = [s["id"] for s in data["workflow"]["steps"]]
    assert ids[:3] == ["mapa", "karta", "osz-prefill"] and "3n-k3c" in ids


def test_exclusive_bind_refuses_a_busy_port():
    """Windows SO_REUSEADDR let two dashboards share 8790 (2026-10-02)."""
    first = _Server(("127.0.0.1", 0), make_handler(App(ws=Workspace(None), token="x")))
    try:
        with pytest.raises(OSError):
            _Server(("127.0.0.1", first.server_address[1]), make_handler(App(token="y")))
    finally:
        first.server_close()


# ── workflow ────────────────────────────────────────────────────────


def _f(kind, name, t):
    return {"kind": kind, "name": name, "path": "/x/" + name, "modified": float(t), "size": 1}


def _states(steps):
    return {s.id: s.status for s in steps}


def test_workflow_fresh_cave_points_at_karta():
    detail = {"leaves": [{"path": "/x"}], "files": [], "karta": {"exists": False}}
    steps = workflow.build(detail)
    current = [s.id for s in steps if s.current]
    assert current == ["karta"]
    assert _states(steps)["3n-k1"] == "blocked"


def test_workflow_survey_change_makes_downstream_stale():
    files = [_f("raw", "a.csx", 100), _f("prep", "a_prep.csx", 200), _f("postp", "a_postp.csx", 300),
             _f("resolved", "a_postp_resolved.csx", 400), _f("plan", "a_plan.pdf", 500),
             _f("profile", "a_profile.pdf", 500), _f("dimenzije", "a_dimenzije.json", 500),
             _f("nacrt", "SB_1220_nacrt.pdf", 600), _f("osz", "SB_1220_OSZ.docx", 50)]
    detail = {"leaves": [{}], "files": files, "karta": {"exists": True}}
    osz = {"opis": "Ulaz je…", "duljina": "18", "dubina": "5"}
    states = _states(workflow.build(detail, osz, dims={"l": 18}))
    assert states["3n-k3c"] == "done" and states["3n-k4"] == "done"
    # The sketch is corrected again after finishing: 3a and everything after it moves.
    files[2] = _f("postp", "a_postp.csx",450)
    states = _states(workflow.build(detail, osz, dims={"l": 18}))
    assert states["3n-k3a"] == "stale"
    # The OSZ is filled after the nacrt was composed: 3c must be redone (postfill).
    files[2] = _f("postp", "a_postp.csx",300)
    files[8] = _f("osz", "SB_1220_OSZ.docx", 700)
    states = _states(workflow.build(detail, osz, dims={"l": 18}))
    assert states["3n-k3c"] == "stale"


def test_workflow_osz_waits_for_measured_lengths():
    files = [_f("osz", "SB_1220_OSZ.docx", 50), _f("dimenzije", "a_dimenzije.json", 60)]
    detail = {"leaves": [{}], "files": files, "karta": {"exists": True}}
    states = _states(workflow.build(detail, {"opis": "x"}, dims={"l": 18}))
    assert states["3n-k4"] == "todo"
    states = _states(workflow.build(detail, {"opis": "x", "duljina": "40", "dubina": "5"}, dims={"l": 18}))
    assert states["3n-k4"] == "stale"  # the OSZ disagrees with the survey
    assert _states(workflow.build(detail, None, "nečitljiv"))["osz-filled"] == "unknown"


def test_workflow_osz_waits_for_the_entrance_cells_too():
    """Project 0005 (2026-10-03): the second prefill pass also writes Broj / Širina /
    Visina ulaza - but only when the finisher witnessed the entrance."""
    files = [_f("osz", "SB_1220_OSZ.docx", 50), _f("dimenzije", "a_dimenzije.json", 60)]
    detail = {"leaves": [{}], "files": files, "karta": {"exists": True}}
    lengths = {"opis": "x", "duljina": "18", "dubina": "5"}
    witnessed = {"l": 18, "entrance_size": {"witnessed": True, "count": 1}}
    # lengths in, entrance cells empty -> run the prefill again
    assert _states(workflow.build(detail, lengths, dims=witnessed))["3n-k4"] == "todo"
    filled = dict(lengths, broj_ulaza="1", sirina_ulaza="0,6", visina_duljina_ulaza="1,4")
    assert _states(workflow.build(detail, filled, dims=witnessed))["3n-k4"] == "done"
    # an unmarked entrance never fills the size cells: lengths alone are done
    unmarked = {"l": 18, "entrance_size": {"witnessed": False, "count": None}}
    assert _states(workflow.build(detail, lengths, dims=unmarked))["3n-k4"] == "done"
    # a dimensions file from before project 0005 (no block) behaves as before
    assert _states(workflow.build(detail, lengths, dims={"l": 18}))["3n-k4"] == "done"


# ── queue, karta, docs (2026-10-02, round 3) ────────────────────────


def test_queue_is_indexed_by_prefix_and_reaches_the_workflow(drive):
    ws, root, leaf = drive
    queue_dir = root / "!!Fotografije ulaza" / "!!Fotografije ulaza za istražit"
    queue_dir.mkdir(parents=True)
    (queue_dir / "SB_1220_ulaz.jpg").write_bytes(b"x")
    (queue_dir / "SB_0977_drugi.jpg").write_bytes(b"x")
    (queue_dir / "bez_prefiksa.jpg").write_bytes(b"x")
    ws._settings = dataclasses.replace(ws._settings, archive_dirs={
        **ws._settings.archive_dirs,
        "queued_photos_dir": "!!Fotografije ulaza/!!Fotografije ulaza za istražit"})
    assert {k: len(v) for k, v in ws.queue().items()} == {1220: 1, 977: 1}
    view = ws.cave_view(1220)
    assert [q["name"] for q in view["queued"]] == ["SB_1220_ulaz.jpg"]
    foto = next(s for s in view["workflow"]["steps"] if s["id"] == "foto")
    assert foto["status"] == "todo" and foto["action"] == "photos-pull"
    assert foto["preset"] == {"--apply": True}
    # a queued photo is servable/deletable like the cave's own
    assert ws.cave_file(1220, str(queue_dir / "SB_1220_ulaz.jpg"), {"queued"})
    assert ws.cave_file(1220, str(queue_dir / "SB_0977_drugi.jpg"), {"queued"}) is None


def test_karta_record_read_from_georef_csv(drive):
    ws, root, _ = drive
    (root / "!!Isječci karte" / "!georef_zapisi.csv").write_text(
        "Redni broj,Ime objekta,Georef zapis,Datum\n"
        "01220,Hrđava špilja,321762;Hrđava špilja;351016;5032974;0.7,2026-09-01\n",
        encoding="utf-8-sig")
    karta = ws.cave_detail(1220)["karta"]
    assert karta["record"]["Ime objekta"] == "Hrđava špilja"
    assert ws.cave_file(1220, karta["path"], {"karta"})["kind"] == "karta"


def test_doc_endpoint_serves_repo_markdown_only(server):
    base, _, _ = server
    status, data = _call(base, "/api/doc?path=STATUS.md")
    assert status == 200 and data["text"].startswith("# STATUS")
    assert _call(base, "/api/doc?path=pyproject.toml")[0] == 403
    assert _call(base, "/api/doc?path=../outside.md")[0] == 403
    assert _call(base, "/api/doc?path=nope.md")[0] == 404


def test_queue_reminder_names_queued_caves(monkeypatch, settings, capsys):
    from cave_dossier import cli
    import cave_dossier.photos.process as process

    monkeypatch.setattr(process, "staged_for_cave",
                        lambda _s, serial: [Path("a.jpg")] * 2 if serial == 7 else [])
    cli._queue_reminder(settings, [7, 8, None])
    out = capsys.readouterr().out
    assert "Redni broj 7" in out and "pull-staged 7 --apply" in out and "8" not in out.replace("7", "")


# ── ★ fast actions + intake create (2026-10-02, round 4) ────────────


def test_every_recipe_step_is_a_parsable_catalog_action():
    for recipe in catalog.RECIPES:
        for step in recipe.steps:
            action = catalog.BY_ID[step.action]
            if action.tool != "cli":
                continue
            args = catalog.build_args(action, broj=1220, query="x", selected=dict(step.options))
            build_parser().parse_args(args)


def _seq(title, code, keep_going=False):
    from cave_dossier.gui.jobs import SequenceStep

    return SequenceStep(title, [sys.executable, "-c", code], title, keep_going)


def test_sequence_stops_on_failure_unless_keep_going(tmp_path):
    jobs = JobManager(None)
    job = jobs.start_sequence("t", [_seq("a", "print('A')"), _seq("b", "raise SystemExit(99)"),
                                    _seq("c", "print('C')")], tmp_path)
    _wait(job)
    text = job.output()[0]
    assert "A" in text and "C\n" not in text and job.returncode == 99
    job = jobs.start_sequence("t", [_seq("b", "raise SystemExit(99)", keep_going=True),
                                    _seq("c", "print('CC'); raise SystemExit(1)")], tmp_path)
    _wait(job)
    assert "CC" in job.output()[0] and job.returncode == 99  # 1 = "not ready", not a failure


def test_recipe_needs_cave_and_confirmation(server):
    base, _, _ = server
    assert _call(base, "/api/recipe", {"recipe": "novi-objekt"})[0] == 400
    assert _call(base, "/api/recipe", {"recipe": "nope", "broj": 1220})[0] == 400
    status, data = _call(base, "/api/recipe", {"recipe": "novi-objekt", "broj": 1220})
    assert status == 409 and "Napravi mapu objekta" in data["error"]
    # the queue step drops out when nothing is queued; skipping everything is refused
    assert _call(base, "/api/recipe", {"recipe": "novi-objekt", "broj": 1220,
                                       "skip": [0, 1, 2, 4], "confirmed": True})[0] == 400


def test_intake_create_makes_then_reuses_the_leaf(settings, tmp_path, capsys):
    from cave_dossier import cli

    root = tmp_path / "Drive"
    intake = root / "!!!Digitalizacija" / "!Za digitalizirat"
    intake.mkdir(parents=True)
    s = dataclasses.replace(settings, local_drive_root=root,
                            archive_dirs={"intake_dir": "!!!Digitalizacija/!Za digitalizirat"})
    assert cli.cmd_intake_create(s, 1) == 0
    made = [d for d in intake.iterdir() if d.is_dir()]
    assert len(made) == 1 and made[0].name.startswith("SB_1_")
    assert cli.cmd_intake_create(s, 1) == 0
    assert [d for d in intake.iterdir() if d.is_dir()] == made
    assert "već postoji" in capsys.readouterr().out
    assert cli.cmd_intake_create(s, 99999) == 99


def test_sb_index_lists_every_row_with_a_redni_broj(drive):
    """The picker can choose a cave that has no folder yet (round 5)."""
    ws, _, _ = drive
    index = ws.sb_index()
    assert index["error"] is None and index["rows"]
    assert all(isinstance(r["broj"], int) and "name" in r for r in index["rows"])
    assert [r["broj"] for r in index["rows"]] == sorted(r["broj"] for r in index["rows"])
    assert ws.sb_index() is index  # cached until refresh
    ws.refresh()
    assert ws._sb_index is None


def test_duplicate_redni_broj_is_found_and_blocks_intake_create(settings, tmp_path, monkeypatch, capsys):
    """Three SB rows shared 1458 on 2026-10-02; the tools must refuse, not merge."""
    from cave_dossier import cli
    from cave_dossier.core.matching import CaveCandidate, duplicate_serials

    def cand(serial, name):
        return CaveCandidate(serial, name, None, None, None, name.lower())

    dups = duplicate_serials([cand(1458, "VP2"), cand(1458, "Ona mala špilja"), cand(1457, "VP1")])
    assert list(dups) == [1458] and len(dups[1458]) == 2

    root = tmp_path / "Drive"
    (root / "!!!Digitalizacija" / "!Za digitalizirat").mkdir(parents=True)
    s = dataclasses.replace(settings, local_drive_root=root,
                            archive_dirs={"intake_dir": "!!!Digitalizacija/!Za digitalizirat"})
    monkeypatch.setattr(cli, "duplicate_serials", lambda _c: {1: [cand(1, "A"), cand(1, "B")]})
    assert cli.cmd_intake_create(s, 1) == 99
    assert not any((root / "!!!Digitalizacija" / "!Za digitalizirat").iterdir())
    assert "nije jedinstven" in capsys.readouterr().err


# ── 3N mapping page (gui/mapping.py) ────────────────────────────────


def test_mapping_page_saves_only_the_difference_and_resets(server):
    base, _, leaf = server
    status, cat = _call(base, "/api/mapping-catalog")
    assert status == 200 and cat["targets"]["point"] and cat["tdx"]
    status, view = _call(base, "/api/mapping/1220")
    assert status == 200 and view["override_path"] is None and view["changed"] == []
    assert view["centerline_types"]["PlotPenColor"] == "color"

    eff = view["effective"]
    eff["postimport"]["centerline"]["PlotPenColor"] = -16776961   # blue
    eff["points"]["air-draught"] = {"label": "Z"}
    status, saved = _call(base, "/api/mapping/1220", {"effective": eff})
    assert status == 200 and saved["changed"] == ["points", "postimport"]
    written = json.loads((leaf / "tdx-mapping-objekt.json").read_text(encoding="utf-8"))
    assert written["points"] == {"air-draught": {"label": "Z"}}
    assert written["postimport"] == {"centerline": {"PlotPenColor": -16776961}}
    assert "lines" not in written  # only the difference is stored

    status, back = _call(base, "/api/mapping/1220/reset", {})
    assert status == 200 and back["override_path"] is None
    assert not (leaf / "tdx-mapping-objekt.json").exists()


def test_mapping_page_refuses_bad_input_and_caves_without_a_folder(server):
    base, _, leaf = server
    _, view = _call(base, "/api/mapping/1220")
    eff = view["effective"]
    eff["points"]["clay"] = {"orientation": 90}            # no target
    status, data = _call(base, "/api/mapping/1220", {"effective": eff})
    assert status == 400 and "clay" in data["error"]
    _, view = _call(base, "/api/mapping/1220")
    eff = view["effective"]
    eff["postimport"]["centerline"]["PlotPenWidth"] = "debelo"
    status, data = _call(base, "/api/mapping/1220", {"effective": eff})
    assert status == 400 and "PlotPenWidth" in data["error"]
    status, data = _call(base, "/api/mapping/999", {"effective": {}})
    assert status == 400 and "nema mapu" in data["error"]
    assert not (leaf / "tdx-mapping-objekt.json").exists()


def test_mapping_page_theme_round_trips_and_draws_previews(server):
    """T4 (project 0007): the cave's theme is the override's "theme"."""
    base, _, leaf = server
    _, view = _call(base, "/api/mapping/1220")
    ids = [t["id"] for t in view["themes"]]
    # boja is the shared default (user, 2026-10-22)
    assert "boja" in ids and "crno-bijelo" in ids and view["effective"]["theme"] == "boja"

    eff = view["effective"]
    eff["theme"] = "crno-bijelo"
    status, saved = _call(base, "/api/mapping/1220", {"effective": eff})
    assert status == 200 and saved["changed"] == ["theme"] and saved["effective"]["theme"] == "crno-bijelo"
    written = json.loads((leaf / "tdx-mapping-objekt.json").read_text(encoding="utf-8"))
    assert {k: v for k, v in written.items() if not k.startswith("_")} == {"theme": "crno-bijelo"}
    _, again = _call(base, "/api/mapping/1220")
    assert again["effective"]["theme"] == "crno-bijelo"

    del eff["theme"]                                   # bez teme: an explicit null
    status, saved = _call(base, "/api/mapping/1220", {"effective": eff})
    assert status == 200 and saved["changed"] == ["theme"] and "theme" not in saved["effective"]
    written = json.loads((leaf / "tdx-mapping-objekt.json").read_text(encoding="utf-8"))
    assert {k: v for k, v in written.items() if not k.startswith("_")} == {"theme": None}

    eff["theme"] = "nema-takve"
    status, data = _call(base, "/api/mapping/1220", {"effective": eff})
    assert status == 400 and "nema-takve" in data["error"]

    status, pics = _call(base, "/api/mapping-theme/boja")
    assert status == 200 and pics["name"] == "Boja" and not pics["monochrome"]
    assert pics["signs"]["water-flow"]["svg"].startswith("<svg") and "#24A9D1" in pics["signs"]["water-flow"]["svg"]
    assert "<line" in pics["lines"]["wall:ice"]["svg"]          # base line under the units
    assert "<line" not in pics["lines"]["wall:blocks"]["svg"]   # style none: units only
    assert "clip-path" in pics["areas"]["ice"]["svg"]
    status, bw = _call(base, "/api/mapping-theme/crno-bijelo")
    assert status == 200 and bw["monochrome"] and "#24A9D1" not in bw["signs"]["water-flow"]["svg"]
    status, data = _call(base, "/api/mapping-theme/nema-takve")
    assert status == 400

    status, back = _call(base, "/api/mapping/1220/reset", {})
    assert status == 200 and back["effective"]["theme"] == "boja"
    assert not (leaf / "tdx-mapping-objekt.json").exists()


def test_catalog_nests_the_sastavnica_under_the_nacrt():
    """4S is a sub-page of 3N in the nav, like Mapiranje simbola (user, 2026-10-03)."""
    from cave_dossier.gui import catalog
    stages = {s["label"]: s for s in catalog.catalog_json()["stages"]}
    assert stages["4S"]["parent"] == "3N"
    assert stages["3N"]["parent"] == "" and stages["4O"]["parent"] == ""

def test_workflow_korak4_touching_the_osz_does_not_stale_3c():
    """KORAK 4 rewrote the measured cells after the nacrt was composed: with its
    sidecar the OSZ counts as old as before, so 3c stays done; a later hand edit
    (another mtime) still makes 3c stale."""
    files = [_f("raw", "a.csx", 100), _f("prep", "a_prep.csx", 200), _f("postp", "a_postp.csx", 300),
             _f("resolved", "a_postp_resolved.csx", 400), _f("plan", "a_plan.pdf", 500),
             _f("profile", "a_profile.pdf", 500), _f("dimenzije", "a_dimenzije.json", 500),
             _f("nacrt", "SB_1220_nacrt.pdf", 600), _f("osz", "SB_1220_OSZ.docx", 700)]
    detail = {"leaves": [{}], "files": files, "karta": {"exists": True}}
    osz = {"opis": "x", "duljina": "18", "dubina": "5"}
    assert _states(workflow.build(detail, osz, dims={"l": 18}))["3n-k3c"] == "stale"
    sidecar = {"osz_mtime_before": 50.0, "osz_mtime_after": 700.0}
    states = _states(workflow.build(detail, osz, dims={"l": 18}, backfill=sidecar))
    assert states["3n-k3c"] == "done" and states["3n-k4"] == "done"
    files[8] = _f("osz", "SB_1220_OSZ.docx", 900)        # edited by hand afterwards
    assert _states(workflow.build(detail, osz, dims={"l": 18}, backfill=sidecar))["3n-k3c"] == "stale"
    assert workflow.last_backfill(None) is None


# ── 3N KORAK 3a layout sheets (gui/layouts.py) ──────────────────────


def test_layouts_endpoint_serves_only_this_caves_postp_files(server, monkeypatch):
    base, _, leaf = server
    asked = []
    monkeypatch.setattr("cave_dossier.gui.server.layouts.menu",
                        lambda tools, path: asked.append(path) or {"layouts": []})
    query = urllib.parse.urlencode({"broj": 1220, "path": str(leaf / "a_postp.csx")})
    status, data = _call(base, "/api/layouts?" + query)
    assert status == 200 and data == {"layouts": []}
    assert asked == [leaf / "a_postp.csx"]

    for other in (leaf / "a_prep.csx", leaf.parent / "elsewhere_postp.csx"):
        query = urllib.parse.urlencode({"broj": 1220, "path": str(other)})
        status, data = _call(base, "/api/layouts?" + query)
        assert status == 404 and "_postp" in data["error"]


def _stub_tools(tmp_path, body):
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "nacrt_finish.py").write_text(
        "import json, sys\n"
        "out = sys.argv[sys.argv.index('--layouts-json') + 1]\n" + body, encoding="utf-8")
    return tools


def test_layouts_menu_runs_the_finisher_once_per_file_version(tmp_path):
    tools = _stub_tools(tmp_path, (
        "import os\n"
        "log = os.path.join(os.path.dirname(__file__), 'calls.txt')\n"
        "open(log, 'a').write('x')\n"
        "json.dump({'layouts': [{'n': 1}], 'source': os.path.basename(sys.argv[1])},"
        " open(out, 'w'))\n"))
    survey = tmp_path / "cave_postp.csx"
    survey.write_text("one", encoding="utf-8")
    assert layouts.menu(tools, survey)["source"] == "cave_postp.csx"
    layouts.menu(tools, survey)
    assert (tools / "calls.txt").read_text() == "x"          # cached
    survey.write_text("changed", encoding="utf-8")
    layouts.menu(tools, survey)
    assert (tools / "calls.txt").read_text() == "xx"         # new version, new run


def test_layouts_menu_reports_a_failed_run(tmp_path):
    tools = _stub_tools(tmp_path, "print('ERROR: cannot process', file=sys.stderr)\nsys.exit(1)\n")
    survey = tmp_path / "cave_postp.csx"
    survey.write_text("x", encoding="utf-8")
    with pytest.raises(layouts.LayoutError, match="cannot process"):
        layouts.menu(tools, survey)


def test_workflow_lists_the_osz_gaps_before_3n():
    """4O `osz provjera` (2026-10-04): an empty field the sastavnica reads keeps
    "OSZ popunjen" open and is announced on KORAK 3c before it prints a "?"."""
    pytest.importorskip("lxml")
    from cave_dossier.osz import provjera

    files = [_f("osz", "SB_1220_OSZ.docx", 50)]
    detail = {"leaves": [{}], "files": files, "karta": {"exists": True}}
    osz = {"opis": "Ulaz je…", "crtali": "L. K.", "mjerili": "A. A.", "clanovi_ekipe": "L. K.",
           "datum_istrazivanja": "2023.", "zapisnicar": "L. K."}
    check = provjera.check_content(osz, ()).to_json()
    steps = {s.id: s for s in workflow.build(detail, osz, osz_check=check)}
    filled = steps["osz-filled"]
    assert filled.status == "todo" and "Nacrt uredio" in filled.note
    assert filled.warnings[0].startswith("Nacrt uredio")      # the 3N ones first
    assert any(w.startswith("Vrsta objekta") for w in filled.warnings)
    assert "Nacrt uredio" in steps["3n-k3c"].warnings[0]
    # Only katastar fields missing: the step is done, the list still shows.
    osz["nacrt_uredio"] = "T. T."
    check = provjera.check_content(osz, ()).to_json()
    steps = {s.id: s for s in workflow.build(detail, osz, osz_check=check)}
    assert steps["osz-filled"].status == "done" and steps["osz-filled"].warnings
    assert steps["3n-k3c"].warnings == []


# ── lifetime: the prod launcher's hidden server (2026-10-22) ───────────


class _FakeServer:
    def __init__(self):
        self.stopped = threading.Event()

    def shutdown(self):
        self.stopped.set()


def test_watchdog_stops_an_idle_server_but_not_while_a_job_runs(tmp_path):
    from cave_dossier.gui.server import watchdog

    app = App(ws=Workspace(None), jobs=JobManager(None), token="x")
    job = app.jobs.start("spava", [sys.executable, "-c", "import time; time.sleep(60)"], "x", tmp_path)
    app.last_seen -= 3600
    fake = _FakeServer()
    thread = threading.Thread(target=watchdog, args=(fake, app, 60, 0.05), daemon=True)
    thread.start()
    time.sleep(0.3)
    assert not fake.stopped.is_set(), "a running job keeps the server up"
    job.kill()
    _wait(job)
    assert fake.stopped.wait(5)


def test_watchdog_keeps_a_server_whose_page_pings(tmp_path):
    from cave_dossier.gui.server import watchdog

    app = App(ws=Workspace(None), jobs=JobManager(None), token="x")
    fake = _FakeServer()
    threading.Thread(target=watchdog, args=(fake, app, 60, 0.05), daemon=True).start()
    time.sleep(0.3)
    assert not fake.stopped.is_set()
    app.stop_requested.set()  # the page's "Zatvori"
    assert fake.stopped.wait(5)


def test_ping_and_shutdown_over_http(server):
    base = server[0]
    assert _call(base, "/api/ping", {}) == (200, {"ok": True, "busy": False})
    assert _call(base, "/api/shutdown", {}, token="wrong")[0] == 403
    assert _call(base, "/api/shutdown", {}) == (200, {"ok": True})


def test_shutdown_asks_before_killing_a_running_job(tmp_path):
    from cave_dossier.gui.server import ApiError

    app = App(ws=Workspace(None), jobs=JobManager(None), token="x")
    job = app.jobs.start("spava", [sys.executable, "-c", "import time; time.sleep(60)"], "x", tmp_path)
    try:
        with pytest.raises(ApiError) as err:
            app.shutdown({})
        assert err.value.status == 409 and not app.stop_requested.is_set()
        assert app.shutdown({"force": True}) == {"ok": True}
        assert app.stop_requested.is_set()
    finally:
        job.kill()
        _wait(job)


def test_state_file_written_and_removed_only_by_its_owner(tmp_path):
    from cave_dossier.gui.server import clear_state, write_state

    app = App(ws=Workspace(None), jobs=JobManager(None), token="tok")
    state = tmp_path / "CaveDossier" / "gui.json"
    write_state(state, app, "http://127.0.0.1:8770/")
    data = json.loads(state.read_text(encoding="utf-8"))
    assert data["port"] == 8770 and data["token"] == "tok" and data["pid"] == os.getpid()
    data["pid"] = -1  # a newer server took the file over
    state.write_text(json.dumps(data), encoding="utf-8")
    clear_state(state)
    assert state.exists()
    write_state(state, app, "http://127.0.0.1:8770/")
    clear_state(state)
    assert not state.exists()


# ── /gost — 3N for a guest survey (gui/gost.py) ─────────────────────


@pytest.fixture()
def gost_root(tmp_path, monkeypatch):
    from cave_dossier.sastavnica import gost as core

    root = tmp_path / "gost"
    monkeypatch.setenv(core.GOST_DIR_ENV, str(root))
    return root


def _upload(base, project, name, payload, token="t0k"):
    query = urllib.parse.urlencode({"id": project, "name": name})
    req = urllib.request.Request(f"{base}/api/gost-upload?{query}", data=payload,
                                 headers={"X-Token": token})
    try:
        with urllib.request.urlopen(req, timeout=10) as res:
            return res.status, json.loads(res.read())
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read())


def test_gost_page_carries_token(server, gost_root):
    base, _, _ = server
    with urllib.request.urlopen(base + "/gost", timeout=10) as res:
        html = res.read().decode("utf-8")
    assert "t0k" in html and "__TOKEN__" not in html and "/static/gost.js" in html


def test_gost_project_round_trip(server, gost_root):
    base, opened, _ = server
    status, view = _call(base, "/api/gost-new", {"name": "Jama Gošća"})
    assert status == 200 and view["id"] == "Jama Gošća"
    status, _ = _upload(base, "Jama Gošća", "export.csx", b"<csurvey/>")
    status, view = _upload(base, "Jama Gošća", "export.csx", b"<csurvey/>")
    assert status == 200
    assert sorted(f["name"] for f in view["files"] if f["kind"] == "raw") == \
        ["export (2).csx", "export.csx"]                 # never overwritten
    # The page sends the whole form: a save replaces, so an emptied cell is cleared.
    status, view = _call(base, "/api/gost-save", {"id": "Jama Gošća", "data": {
        "ime_objekta": "Jama Gošća", "crtali": "Ana Kovač", "datum": "", "x": "y"}})
    assert view["data"] == {"ime_objekta": "Jama Gošća", "crtali": "Ana Kovač"}
    status, page = _call(base, "/api/gost")
    assert [p["id"] for p in page["projects"]] == ["Jama Gošća"]
    assert {s["id"] for s in page["steps"]} >= {"k1", "k3a", "k3b", "k3c"}
    status, _ = _call(base, "/api/gost-open", {"id": "Jama Gošća"})
    assert status == 200 and opened[-1] == gost_root / "Jama Gošća"


def test_gost_guards(server, gost_root, tmp_path):
    base, opened, _ = server
    _call(base, "/api/gost-new", {"name": "Jama"})
    outside = tmp_path / "tajno.txt"
    outside.write_text("x", encoding="utf-8")
    assert _upload(base, "Jama", "evil.bat", b"x")[0] == 400
    assert _upload(base, "Jama", "a.csx", b"x", token="krivo")[0] == 403
    assert _upload(base, "../Jama", "a.csx", b"x")[0] == 400
    assert _call(base, "/api/gost-open", {"id": "Jama", "path": str(outside)})[0] == 400
    assert _call(base, "/api/gost-project?id=..")[0] == 404
    assert opened == []


def test_gost_steps_build_the_catalog_argv(gost_root):
    from cave_dossier.gui import gost as gui_gost

    gui_gost.create("Jama")
    folder = gost_root / "Jama"
    with pytest.raises(gui_gost.GostApiError, match="nema datoteke"):
        gui_gost.step_args("Jama", "k1", None)
    raw = folder / "jama.csx"
    raw.write_text("x", encoding="utf-8")
    (folder / "jama_postp.csx").write_text("x", encoding="utf-8")

    action, args, _ = gui_gost.step_args("Jama", "k1", "C:/drugdje/tude.csx")
    assert action.id == "3n-k1" and args == [str(raw), "--force"]   # foreign file ignored
    _, args, _ = gui_gost.step_args("Jama", "k3a", None)
    assert "--yes" in args and "--layout" not in args
    _, args, _ = gui_gost.step_args("Jama", "k3a", None, layout="2", dry_run=True)
    assert args[-3:] == ["--layout", "2", "--dry-run"] and "--yes" not in args
    action, args, _ = gui_gost.step_args("Jama", "k3c", None)
    assert action is None and args == ["gost", "nacrt", str(folder.resolve())]
    build_parser().parse_args(args)                               # a real CLI command
    with pytest.raises(gui_gost.GostApiError):
        gui_gost.step_args("Jama", "m1", None)                     # manual: nothing to run


def test_gost_mapping_is_the_folder_override_korak1_and_2_read(gost_root):
    from cave_dossier.gui import gost as gui_gost
    from cave_dossier.gui import mapping
    from cave_dossier.gui.state import tools_dir

    tools = tools_dir()
    if tools is None or not mapping.theme_list(tools):
        pytest.skip("no 3N tools / themes here")
    gui_gost.create("Jama")
    folder = gost_root / "Jama"
    tm = mapping._module(tools, "tdx_mapping.py")
    korak = lambda: tm.effective_for(str(folder / "jama_prep.csx"),  # noqa: E731
                                     str(tools / "tdx-mapping.json"))[0]
    view = gui_gost.mapping_api("Jama")
    assert view["label"] == "Jama" and view["override"] is None
    assert view["effective"] == korak()
    other = next(t["id"] for t in view["themes"] if t["id"] != view["default"].get("theme"))

    eff = dict(view["effective"], theme=other)
    eff["points"] = dict(eff.get("points", {}), **{"nova-tocka": {"to": "stalactite"}})
    view = gui_gost.mapping_api("Jama", eff, save=True)
    assert korak()["theme"] == other and korak()["points"]["nova-tocka"] == {"to": "stalactite"}
    assert any(f["kind"] == "mapiranje" for f in gui_gost.view("Jama")["files"])
    eff = dict(view["effective"])
    del eff["theme"]
    gui_gost.mapping_api("Jama", eff, save=True)
    assert "theme" not in korak()                               # "bez teme" sticks
    gui_gost.mapping_api("Jama", reset=True)
    assert not (folder / tm.OVERRIDE_NAME).exists()
    with pytest.raises(gui_gost.GostApiError, match="Nepoznata tema"):
        gui_gost.mapping_api("Jama", dict(view["effective"], theme="nema-je"), save=True)


def test_gost_layouts_only_for_the_projects_own_postp(server, gost_root, tmp_path):
    base, _, _ = server
    _call(base, "/api/gost-new", {"name": "Jama"})
    foreign = tmp_path / "tude_postp.csx"
    foreign.write_text("x", encoding="utf-8")
    query = urllib.parse.urlencode({"id": "Jama", "path": str(foreign)})
    status, body = _call(base, "/api/gost-layouts?" + query)
    assert status == 400 and "Nije _postp" in body["error"]
    assert _call(base, "/api/gost-mapping?id=../x")[0] == 400
    assert _call(base, "/api/gost-mapping?id=../x&reset=1", {})[0] == 400


def test_open_in_csurvey_answers_once_its_window_is_up(monkeypatch, tmp_path):
    # The page shows "Otvaram cSurvey…" until this answer; `ready` says whether
    # the window was seen or the wait gave up (the page then says it is still starting).
    from cave_dossier.gui import server as srv

    class Proc:
        pid, polls = 4242, 0

        def poll(self):
            Proc.polls += 1
            return None

    monkeypatch.setattr(srv.subprocess, "Popen", lambda argv, **kw: Proc())
    monkeypatch.setattr(srv, "_wait_for_window", lambda proc: proc.pid == 4242)
    assert srv._open_with_os(tmp_path / "a.csx", app=tmp_path / "cSurveyPC.exe") is True
    monkeypatch.undo()
    if os.name == "nt":   # a process with no window: the wait gives up, never hangs
        assert srv._wait_for_window(Proc(), timeout=0.6) is False and Proc.polls >= 2


def test_csurvey_status_feeds_the_3n_setup_panel(server, monkeypatch, tmp_path):
    # The 3N panel's chips come from the tools' csurvey_status.py; cached, a
    # refresh asks again, and a broken script means no chips, never an error.
    from cave_dossier.gui import server as srv
    base, _, _ = server
    tools = tmp_path / "tools"
    tools.mkdir()
    script = tools / "csurvey_status.py"
    script.write_text('import json; print(json.dumps({"local": "ok", "settings": "bad", "ngen": "ne"}))\n')
    monkeypatch.setattr(srv, "tools_dir", lambda: tools)
    status, body = _call(base, "/api/csurvey-status")
    assert status == 200 and body == {"local": "ok", "settings": "bad", "ngen": "ne"}
    script.write_text("raise SystemExit('pukla')\n")
    assert _call(base, "/api/csurvey-status")[1]["settings"] == "bad"      # cached
    assert _call(base, "/api/csurvey-status?refresh=1") == (200, {})


def test_geo_status_feeds_the_4g_setup_panel(tmp_path, monkeypatch):
    # The 4G 'JEDNOKRATNO' panel's chips: file checks under geo.data_dir and
    # find_spec for the [geo] extra — states for nothing, a partial and a
    # full provisioning.
    from cave_dossier.gui import geo_status

    monkeypatch.setattr(geo_status, "_has", lambda module: True)
    assert geo_status.status(None) == {"extra": "ok", "admin": "missing", "rgi": "missing",
                                       "dem": "no-index", "dem_tiles": 0}
    for name in ("naselja.gpkg", "jls.gpkg"):
        (tmp_path / name).write_bytes(b"")
    (tmp_path / "el_cov_index.gml").write_bytes(b"")
    partial = geo_status.status(tmp_path)
    assert partial["admin"] == "missing" and partial["dem"] == "none"
    (tmp_path / "zupanije.gpkg").write_bytes(b"")
    (tmp_path / "rgi_named_places.gpkg").write_bytes(b"")
    (tmp_path / "dem").mkdir()
    for n in (1, 2):
        (tmp_path / "dem" / f"RH_ELEV_{n}.tif").write_bytes(b"")
    assert geo_status.status(tmp_path) == {"extra": "ok", "admin": "ok", "rgi": "ok",
                                           "dem": "ok", "dem_tiles": 2}
    monkeypatch.setattr(geo_status, "_has", lambda module: module != "rasterio")
    assert geo_status.status(tmp_path)["extra"] == "missing"


def test_geo_status_endpoint(server):
    base, _, _ = server
    status, body = _call(base, "/api/geo-status")
    assert status == 200 and set(body) == {"extra", "admin", "rgi", "dem", "dem_tiles"}


def test_top_panels_match_their_catalog_groups():
    """A folded panel is found by its catalog group name (app.js TOP_GROUPS):
    a renamed group would silently drop its actions back into the plain list,
    and a panel's status endpoint must be one the server answers."""
    import re

    app_js = (Path(catalog.__file__).parent / "static" / "app.js").read_text(encoding="utf-8")
    block = app_js[app_js.index("const TOP_GROUPS = {"):]
    block = block[:block.index("\n};")]
    groups = dict(re.findall(r'^  "([^"]+)": \{ kind: "([^"]+)"', block, flags=re.M))
    assert groups == {"cSurvey – instalacija i postavke": "setup",
                      "Jednokratno – Preuzmi geo podatke": "geo",
                      "Dijagnostika": "diag"}
    by_id = {a.id: a for a in catalog.ACTIONS}
    assert by_id["geo-fetch"].group == "Jednokratno – Preuzmi geo podatke"
    assert by_id["3n-k0-ngen"].group == "cSurvey – instalacija i postavke"
    assert set(re.findall(r'status: "([^"]+)"', block)) == {"csurvey-status", "geo-status"}


def test_geo_map_endpoints(server, monkeypatch, tmp_path):
    # 4G map: the cached map.json and hillshade, the build through the CLI,
    # and the Lokalitet choice saved into the cave's leaf.
    from cave_dossier.gui import server as srv
    base, _, leaf = server
    runs = tmp_path / "runs-geo"
    monkeypatch.setattr(srv.App, "geo_map_dir", staticmethod(lambda broj: runs / f"SB_{broj:04d}"))

    status, body = _call(base, "/api/geo-map?broj=1220")
    assert status == 200 and body == {"data": None, "choice": None, "has_leaf": True}

    (runs / "SB_1220").mkdir(parents=True)
    (runs / "SB_1220" / "map.json").write_text('{"version": 1, "toponyms": []}', encoding="utf-8")
    (runs / "SB_1220" / "hillshade.png").write_bytes(b"\x89PNG-fake")
    assert _call(base, "/api/geo-map?broj=1220")[1]["data"] == {"version": 1, "toponyms": []}
    with urllib.request.urlopen(base + "/api/geo-hillshade?broj=1220&t=t0k", timeout=10) as res:
        assert res.read() == b"\x89PNG-fake" and res.headers["Content-Type"] == "image/png"
    with pytest.raises(urllib.error.HTTPError) as err:
        urllib.request.urlopen(base + "/api/geo-hillshade?broj=1220&t=wrong", timeout=10)
    assert err.value.code == 403

    # Save: the names land in the leaf, in the order sent; reset deletes the file.
    status, body = _call(base, "/api/geo-lokalitet", {
        "broj": 1220, "names": ["Vodeni dolac", "Risnjak"], "point": {"x": 351016, "y": 5032974}})
    assert status == 200 and body["choice"]["names"] == ["Vodeni dolac", "Risnjak"]
    saved = json.loads((leaf / "lokalitet-objekt.json").read_text(encoding="utf-8"))
    assert saved["lokalitet"] == ["Vodeni dolac", "Risnjak"] and saved["point"]["x"] == 351016
    assert _call(base, "/api/geo-map?broj=1220")[1]["choice"]["names"] == ["Vodeni dolac", "Risnjak"]
    status, body = _call(base, "/api/geo-lokalitet", {"broj": 1220, "reset": True})
    assert status == 200 and body["choice"] is None
    assert not (leaf / "lokalitet-objekt.json").exists()
    # A cave without its SB_ folder has nowhere to keep a choice.
    assert _call(base, "/api/geo-lokalitet", {"broj": 4321, "names": ["X"]})[0] == 400

    # Build: runs `geo map <broj> --json` and takes its last line.
    seen = {}

    class Done:
        returncode = 0
        stdout = 'SB mode: LIVE\n{"version": 1, "toponyms": [{"name": "Vrh"}]}\n'
        stderr = ""

    def fake_run(argv, **kwargs):
        seen["argv"] = argv
        return Done()

    monkeypatch.setattr(srv.subprocess, "run", fake_run)
    status, body = _call(base, "/api/geo-map", {"broj": 1220, "force": True})
    assert status == 200 and body["data"]["toponyms"] == [{"name": "Vrh"}]
    assert seen["argv"][-5:] == ["geo", "map", "1220", "--json", "--force"]
    Done.returncode, Done.stdout, Done.stderr = 2, "", "No SB row carries Redni broj 1220."
    status, body = _call(base, "/api/geo-map", {"broj": 1220})
    assert status == 400 and "No SB row" in body["error"]


def test_workflow_locality_choice_after_the_osz_makes_it_stale():
    # 4G project 0001: a Lokalitet saved on the map after the OSZ was made is
    # not in the OSZ yet – "Pripremi OSZ" turns amber and says why.
    files = [_f("osz", "SB_1220_OSZ.docx", 100), _f("other", "lokalitet-objekt.json", 50)]
    detail = {"leaves": [{}], "files": files, "karta": {"exists": True}}
    assert _states(workflow.build(detail))["osz-prefill"] == "done"
    files[1] = _f("other", "lokalitet-objekt.json", 200)
    step = next(s for s in workflow.build(detail) if s.id == "osz-prefill")
    assert step.status == "stale" and "karti" in step.note


# ── 3N Deklinacija (project 0008) ───────────────────────────────────

_DECL_CSX = """<?xml version="1.0" encoding="utf-8"?>
<csurvey version="1.14"><properties nordcorrectionmode="{mode}"><sessions>
<session date="2025.06.18" description="d" nordtype="0" declinationenabled="{on}" declination="{d}" />
</sessions></properties><segments /><plan><layers /></plan></csurvey>
"""


def _decl_csx(path, north="Nm"):
    ng = north == "Ng"
    path.write_text(_DECL_CSX.format(mode="1" if ng else "0", on="1" if ng else "0",
                                     d="4.50" if ng else "0.00"), encoding="utf-8")


def _done_chain():
    return [_f("raw", "a.csx", 100), _f("prep", "a_prep.csx", 200), _f("postp", "a_postp.csx", 300),
            _f("resolved", "a_postp_resolved.csx", 400), _f("plan", "a_plan.pdf", 500),
            _f("profile", "a_profile.pdf", 500), _f("dimenzije", "a_dimenzije.json", 500),
            _f("nacrt", "SB_1220_nacrt.pdf", 600), _f("osz", "SB_1220_OSZ.docx", 50)]


def test_workflow_declination_change_stales_3a_to_3c():
    detail = {"leaves": [{}], "files": _done_chain(), "karta": {"exists": True}}
    osz = {"opis": "x", "duljina": "18", "dubina": "5"}
    agree = {"enabled": False, "postp": "Nm", "resolved": "Nm", "postp_name": "a_postp.csx"}
    states = _states(workflow.build(detail, osz, dims={"l": 18}, declination=agree))
    assert states["3n-k3a"] == states["3n-k3b"] == states["3n-k3c"] == "done"
    # ticked, KORAK 2 long done: the _postp must be turned first
    steps = workflow.build(detail, osz, dims={"l": 18}, declination=dict(agree, enabled=True))
    a3 = next(s for s in steps if s.id == "3n-k3a")
    assert (a3.status, a3.action) == ("stale", "3n-dekl-apply")
    assert _states(steps)["3n-k3b"] == _states(steps)["3n-k3c"] == "stale"
    # the _postp turned, the finished file not yet: 3a again
    steps = workflow.build(detail, osz, dims={"l": 18},
                           declination={"enabled": True, "postp": "Ng", "resolved": "Nm"})
    a3 = next(s for s in steps if s.id == "3n-k3a")
    assert (a3.status, a3.action) == ("stale", "3n-k3a")
    # unticked again: back to magnetic
    steps = workflow.build(detail, osz, dims={"l": 18},
                           declination={"enabled": False, "postp": "Ng", "resolved": "Ng"})
    assert next(s for s in steps if s.id == "3n-k3a").action == "3n-dekl-off"


def test_declination_page_saves_the_setting_and_reads_file_states(server):
    base, _, leaf = server
    _decl_csx(leaf / "a_postp.csx")
    status, view = _call(base, "/api/declination/1220")
    assert status == 200 and view["enabled"] is False
    assert view["session_dates"] == ["2025-06-18"]
    postp = next(f for f in view["files"] if f["kind"] == "postp")
    assert postp["label"] == "Nm 2025"
    assert view["stale_files"] == []

    status, saved = _call(base, "/api/declination/1220",
                          {"enabled": True, "date": None, "manual_value": "4,5"})
    assert status == 200 and saved["enabled"] is True and saved["manual_value"] == 4.5
    written = json.loads((leaf / "deklinacija-objekt.json").read_text(encoding="utf-8"))
    assert written["enabled"] is True and written["date"] is None
    assert saved["stale_files"] == ["a_postp.csx"]          # the _postp still says Nm

    status, data = _call(base, "/api/declination/1220", {"enabled": True, "date": "2009-01-01"})
    assert status == 400 and "2010" in data["error"]
    status, data = _call(base, "/api/declination/999", {"enabled": True})
    assert status == 400 and "nema mapu" in data["error"]


def test_declination_actions_are_in_the_catalog():
    from cave_dossier.gui import catalog
    apply, off = catalog.BY_ID["3n-dekl-apply"], catalog.BY_ID["3n-dekl-off"]
    assert apply.tool == off.tool == "declination.py"
    assert apply.file_kind == off.file_kind == "postp"
    assert apply.writes and off.writes                      # asks before it runs


def test_gost_declination_uses_the_typed_coordinates_and_the_project_folder(server, gost_root):
    from cave_dossier.gui import gost as gui_gost

    base, _, _ = server
    _call(base, "/api/gost-new", {"name": "Jama"})
    folder = gost_root / "Jama"
    _decl_csx(folder / "jama_postp.csx")
    _call(base, "/api/gost-save", {"id": "Jama", "data": {"htrs": "345000 5010000"}})
    status, view = _call(base, "/api/gost-declination?id=Jama")
    assert status == 200 and view["coords"] == {"src": "gost", "x": 345000.0, "y": 5010000.0}
    assert "345000" in view["coords_text"]
    status, view = _call(base, "/api/gost-declination?id=Jama", {"enabled": True})
    assert status == 200 and view["enabled"] is True
    assert (folder / "deklinacija-objekt.json").is_file()
    # the turn of an existing _postp is a hidden step, never in the page's list
    action, args, _ = gui_gost.step_args("Jama", "dekl-apply", None)
    assert action.id == "3n-dekl-apply" and args == ["apply", str(folder / "jama_postp.csx")]
    _, page = _call(base, "/api/gost")
    assert not any(s["id"].startswith("dekl") for s in page["steps"])
