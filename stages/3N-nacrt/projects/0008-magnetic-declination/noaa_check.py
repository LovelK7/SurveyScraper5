#!/usr/bin/env python3
"""Dev-only cross-check: declination.py (offline WMM, pygeomag) against NOAA's
online calculator (WMM for 2025+, IGRF before – NOAA only serves the
current WMM). Not shipped; production never touches the network (C3).

    python noaa_check.py points                 # the T2 reference points
    python noaa_check.py sweep results.json     # T8: every row of a `show --json` sweep

NOAA's calculator wants a key: NOAA_API_KEY from the environment or .env,
else the public demo key the original SurveyScraper used (magdec.py, read-only
reference – the request shape was taken from it, no code copied). Requests are
throttled to one a second.
"""

import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "stages" / "3N-nacrt" / "production" / "tools"))
import declination  # noqa: E402

URL = "https://www.ngdc.noaa.gov/geomag-web/calculators/calculateDeclination"
DEMO_KEY = "zNEw7"

# name, lat, lon, date — spread over Croatia and over three WMM releases
POINTS = [
    ("Rijeka (Gorski kotar)", 45.33, 14.45, date(2025, 6, 18)),
    ("Velebit", 44.55, 15.30, date(2018, 8, 13)),
    ("Biokovo", 43.33, 17.05, date(2012, 5, 1)),
]


def key():
    if os.environ.get("NOAA_API_KEY"):
        return os.environ["NOAA_API_KEY"]
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.startswith("NOAA_API_KEY="):
                return line.split("=", 1)[1].strip()
    return DEMO_KEY


def noaa(lat, lon, d):
    q = urllib.parse.urlencode({
        # NOAA serves only the current WMM release; older dates go to IGRF, an
        # independent model that agrees with WMM to ~0.1 deg.
        "lat1": lat, "lon1": lon, "model": "WMM" if d.year >= 2025 else "IGRF", "startYear": d.year,
        "startMonth": d.month, "startDay": d.day, "key": key(), "resultFormat": "json"})
    req = urllib.request.Request(URL + "?" + q, headers={"User-Agent": "cave-dossier-dev"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return float(json.load(r)["result"][0]["declination"])


def main(argv):
    rows = []
    if argv[:1] == ["sweep"]:
        for info in json.loads(Path(argv[1]).read_text(encoding="utf-8")):
            for s in info.get("computed", []):
                if s.get("value") is None or not info.get("latlon"):
                    continue
                rows.append((info["name"], info["latlon"][0], info["latlon"][1],
                             date.fromisoformat(s["date"]), s["value"]))
    else:
        for name, lat, lon, d in POINTS:
            rows.append((name, lat, lon, d, declination.compute(lat, lon, d, 4)[0]))
    worst = 0.0
    for name, lat, lon, d, ours in rows:
        theirs = noaa(lat, lon, d)
        worst = max(worst, abs(ours - theirs))
        print("%-28s %8.4f %8.4f %s  WMM offline %7.3f  NOAA %7.3f  delta %+.3f"
              % (name[:28], lat, lon, d, ours, theirs, ours - theirs))
        time.sleep(1)
    print("max |delta| = %.3f deg over %d point(s)" % (worst, len(rows)))


if __name__ == "__main__":
    main(sys.argv[1:])
