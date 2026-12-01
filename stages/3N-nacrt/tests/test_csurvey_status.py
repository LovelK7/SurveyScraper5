"""csurvey_status — KORAK 0 at a glance for the dashboard's 3N setup panel."""

import json
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "production" / "tools"
sys.path.insert(0, str(TOOLS))

import csurvey_status as cs  # noqa: E402


def test_status_combines_the_three_tools(monkeypatch):
    monkeypatch.setattr(cs.csurvey_local, "state", lambda src, dest: "old")
    monkeypatch.setattr(cs.csurvey_ngen, "state", lambda exe: "da")
    monkeypatch.setattr(cs, "_settings", lambda: "ok")
    assert cs.status() == {"local": "old", "settings": "ok", "ngen": "da"}


def test_a_failing_tool_degrades_to_a_neutral_state(monkeypatch):
    def boom(*a):
        raise OSError("Drive nije dostupan")
    monkeypatch.setattr(cs.csurvey_local, "state", boom)
    monkeypatch.setattr(cs.csurvey_ngen, "state", boom)
    monkeypatch.setattr(cs.csurvey_app_settings, "load_profile", boom)
    assert cs.status() == {"local": "no-source", "settings": "unknown", "ngen": "ne"}


def test_the_script_prints_one_json_line():
    done = subprocess.run([sys.executable, str(TOOLS / "csurvey_status.py")],
                          capture_output=True, text=True, timeout=60)
    assert set(json.loads(done.stdout.strip().splitlines()[-1])) == {"local", "settings", "ngen"}
