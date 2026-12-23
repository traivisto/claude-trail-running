#!/usr/bin/env python3
"""
fitness_dashboard.py
────────────────────
Data for the dashboard's Fitness tab (imported by update-dashboard.py).

Reads ATHLETE_DIR/test-results.csv: one row per controlled test, columns
    date,test,primary,low,high,hr_avg,hr_max,weight_kg,conditions,activity_id,note
with `test` one of
    cooper  primary = distance in m (best estimate), low/high = plausible range, hr_avg/hr_max of the 12 min
    route   primary = climb-part pace in s/km (fixed-route test, from `route_test.py`), hr_avg = climb-part HR
    lthr    primary = LTHR in bpm, hr_max = max HR (reference row, not charted)
Empty cells are fine. The file is written by whoever logs the TEST event (see CLAUDE.md, Events log scope).

Why a table and not the activity cache: the interesting numbers (lap-counted Cooper distance, climb-part
pace from GPS) are not in the cache, and uncontrolled easy runs are too noisy to say anything about fitness.

build() returns a list of dicts (oldest first) or None when the file is missing/empty. Pure stdlib.
"""

import csv
from pathlib import Path

TESTS = ("cooper", "route", "lthr")


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def build(athlete: Path):
    path = athlete / "test-results.csv"
    if not path.exists():
        return None
    out = []
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            test = (r.get("test") or "").strip().lower()
            date = (r.get("date") or "").strip()
            if test not in TESTS or not date:
                continue
            out.append({
                "date": date, "test": test,
                "primary": _num(r.get("primary")), "low": _num(r.get("low")), "high": _num(r.get("high")),
                "hr_avg": _num(r.get("hr_avg")), "hr_max": _num(r.get("hr_max")),
                "weight": _num(r.get("weight_kg")),
                "conditions": (r.get("conditions") or "").strip(),
                "note": (r.get("note") or "").strip(),
            })
    out.sort(key=lambda t: t["date"])
    return out or None


if __name__ == "__main__":
    import json
    from resolve_athlete import resolve
    print(json.dumps(build(resolve()), ensure_ascii=False, indent=1))
