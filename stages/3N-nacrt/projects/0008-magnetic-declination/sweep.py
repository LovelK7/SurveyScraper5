#!/usr/bin/env python3
"""T8 live sweep (dev only): `declination.show` over every SB cave that has
coordinates and a survey file in its intake leaf, plus the spread of the
declination over every SB coordinate (the default point's worst error).

    python sweep.py OUT.json        # then: python noaa_check.py sweep OUT.json

Reads the live SB and the Drive through the dashboard's own Workspace (the
same SB index and leaves the Deklinacija page uses). Writes nothing but OUT.
"""

import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "stages" / "3N-nacrt" / "production" / "tools"))
import declination  # noqa: E402

from cave_dossier.gui.state import Workspace  # noqa: E402

DAY = datetime.date(2025, 6, 1)      # one date for the spread over Croatia


def main(out_path):
    ws = Workspace()
    index = ws.sb_index()
    if index["error"]:
        print("SB:", index["error"])
    rows = [r for r in index["rows"] if r.get("x") and r.get("y")]
    print("SB rows with X/Y HTRS: %d of %d" % (len(rows), len(index["rows"])))

    # the spread: every SB coordinate on one day
    p = declination.defaults()["default_point"]
    centre = declination.compute(p["lat"], p["lon"], DAY, 3)[0]
    values = []
    for r in rows:
        try:
            lat, lon = declination.htrs_to_wgs84(r["x"], r["y"])
        except Exception:
            continue
        if not (42 < lat < 47 and 13 < lon < 20):
            continue            # a mistyped coordinate outside Croatia
        values.append((declination.compute(lat, lon, DAY, 3)[0], r["broj"]))
    lo, hi = min(values), max(values)
    worst = max(abs(v - centre) for v, _ in values)
    print("spread on %s over %d caves: %.2f (SB %d) .. %.2f (SB %d); default point %.2f, "
          "worst error %.2f deg" % (DAY, len(values), lo[0], lo[1], hi[0], hi[1], centre, worst))

    # show over every cave with a survey
    by_broj = {r["broj"]: r for r in rows}
    shown, problems = [], []
    for leaf in ws.caves()[0]:
        row = by_broj.get(leaf.broj)
        if row is None:
            continue
        detail = ws.cave_detail(leaf.broj)
        surveys = sorted((f for f in detail["files"]
                          if f["kind"] in ("raw", "prep", "postp", "resolved")
                          and f["name"].lower().endswith((".csx", ".csz"))),
                         key=lambda f: f["modified"], reverse=True)
        if not surveys:
            continue
        f = surveys[0]
        coords = {"src": "SB", "x": row["x"], "y": row["y"]}
        try:
            info = declination.show(f["path"], coords=coords)
        except Exception as exc:  # noqa: BLE001 — a sweep reports, never stops
            problems.append("SB %d %s: %s" % (leaf.broj, f["name"], exc))
            continue
        info["broj"] = leaf.broj
        info["latlon"] = list(declination.htrs_to_wgs84(row["x"], row["y"]))
        shown.append(info)
        vals = ", ".join(r["error"] or "%.2f" % r["value"] for r in info["computed"])
        print("SB %-5d %-40s %-10s %s" % (leaf.broj, f["name"][:40], info["label"], vals))
    blocked = [i for i in shown if not i["can_apply"]]
    print("\n%d caves shown, %d could not be corrected as they are, %d unreadable"
          % (len(shown), len(blocked), len(problems)))
    for i in blocked:
        print("  blocked SB %d %s: %s" % (i["broj"], i["name"], "; ".join(
            r["error"] for r in i["computed"] if r["error"]) or "GPS"))
    for line in problems:
        print("  " + line)
    Path(out_path).write_text(json.dumps(shown, ensure_ascii=False, indent=1, default=str),
                              encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
