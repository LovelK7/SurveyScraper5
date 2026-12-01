"""csurvey_ngen — the optional KORAK 0 step that NGen-compiles cSurvey (start-up
~20 s -> ~10 s, measured 2026-12-01). The real ngen and its UAC prompt are
stubbed: `runner` stands in for `ngen display`, `elevate` for the elevated run."""

import io
import json
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "production" / "tools"
sys.path.insert(0, str(TOOLS))

import csurvey_ngen as ng  # noqa: E402


def _exe(tmp_path):
    exe = tmp_path / "csurvey64" / "cSurveyPC.exe"
    exe.parent.mkdir()
    exe.write_bytes(b"MZ")
    return str(exe)


def _display(*roots):
    out = "NGEN Roots:\n\n" + "".join("%s \n" % r for r in roots) + "\nNative Images:\n"
    return lambda argv, **kw: subprocess.CompletedProcess(argv, 0, stdout=out)


def test_state_reads_ngen_display_and_the_stamp(tmp_path):
    exe = _exe(tmp_path)
    assert ng.state(str(tmp_path / "nema.exe")) == "nema-csurveya"
    assert ng.state(exe, _display()) == "ne"
    assert ng.state(exe, _display(exe.upper())) == "da"          # paths compare case-blind
    Path(exe).with_name(ng.STAMP).write_text(json.dumps({"exe_size": 1, "exe_mtime": 0}))
    assert ng.state(exe, _display(exe)) == "zastarjelo"         # cSurvey replaced since


def test_install_stamps_the_exe_and_prints_the_log(tmp_path, monkeypatch):
    monkeypatch.setattr(ng.os, "name", "nt")
    monkeypatch.setattr(ng, "ngen_exe", lambda: sys.executable)  # any existing file
    exe = _exe(tmp_path)

    def elevate(target, log):
        assert target == exe
        Path(log).write_text("Failed to load dependency System.Memory of assembly CsvHelper\n"
                             "Compiling assembly cSurveyPC\nDevExpress.Utils ok\n")
        return 0, None

    out = io.StringIO()
    assert ng.cmd_install(exe, out, elevate) == 0
    said = out.getvalue()
    assert "DevExpress.Utils ok" in said and "Gotovo" in said
    assert "System.Memory" not in said and "1 pomocnih DLL-ova" in said   # ngen's noise, counted
    assert json.loads(Path(exe).with_name(ng.STAMP).read_text()) == ng.exe_stamp(exe)


def test_a_refused_uac_prompt_is_a_message_not_a_crash(tmp_path, monkeypatch):
    monkeypatch.setattr(ng.os, "name", "nt")
    monkeypatch.setattr(ng, "ngen_exe", lambda: sys.executable)
    exe = _exe(tmp_path)
    out = io.StringIO()
    assert ng.cmd_install(exe, out, lambda e, l: (None, "odbijeno")) == 1
    assert "Nije napravljeno: odbijeno" in out.getvalue()
    assert not Path(exe).with_name(ng.STAMP).exists()


def test_no_csurvey_says_where_to_get_it(tmp_path, monkeypatch):
    monkeypatch.setattr(ng.os, "name", "nt")
    out = io.StringIO()
    assert ng.cmd_install(str(tmp_path / "cSurveyPC.exe"), out, lambda e, l: (0, None)) == 1
    assert "Kopiraj cSurvey" in out.getvalue()
