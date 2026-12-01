#!/usr/bin/env python3
"""KORAK 0 at a glance: is cSurvey set up on this computer? Never writes.

One JSON line for the dashboard's 3N "cSurvey – instalacija i postavke" panel
(its header icons, and whether the panel opens by itself):

  {"local":    "ok" | "missing" | "old" | "no-source",   # csurvey_local.state
   "settings": "ok" | "bad" | "unknown",                  # csurvey_app_settings
   "ngen":     "da" | "ne" | "zastarjelo" | "nema-csurveya"}  # csurvey_ngen.state

Usage:
  python csurvey_status.py          # the JSON line

Stdlib only - the kit runs on operators' machines.
"""

import json
import sys

sys.dont_write_bytecode = True

import os  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import csurvey_app_settings  # noqa: E402
import csurvey_local  # noqa: E402
import csurvey_ngen  # noqa: E402


def _settings():
    try:
        key, settings = csurvey_app_settings.load_profile(csurvey_app_settings.DEFAULT_PROFILE)
        reg = csurvey_app_settings.WinRegistry(key)
        return "bad" if csurvey_app_settings.mismatches(settings, reg) else "ok"
    except Exception:  # noqa: BLE001 - no registry, no profile: say "unknown"
        return "unknown"


def status():
    out = {}
    try:
        out["local"] = csurvey_local.state(csurvey_local.drive_dir(), csurvey_local.local_dir())
    except Exception:  # noqa: BLE001
        out["local"] = "no-source"
    out["settings"] = _settings()
    try:
        out["ngen"] = csurvey_ngen.state(csurvey_ngen.target())
    except Exception:  # noqa: BLE001
        out["ngen"] = "ne"
    return out


if __name__ == "__main__":
    print(json.dumps(status()))
