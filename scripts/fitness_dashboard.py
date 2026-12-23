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

build() returns a list of dicts (oldest first) or None when the file is missing/empty.

Quality sessions (second source): ATHLETE_DIR/interval-splits.csv holds the ACTIVE (work) laps of structured
threshold / VO2max sessions, copied unchanged from `get_activity_splits`:
    activity_id,date,kind,lap_number,distance_m,duration_s,avg_hr,elevation_gain_m,elevation_loss_m
with kind = threshold | vo2max. build_sessions() joins consecutive work laps into intervals (the watch auto-splits
every 1000 m, a recovery lap breaks the run of lap numbers) and returns per session the work pace (s/km, total work
time / total work distance), duration-weighted HR and the single intervals. Warm-up, recoveries and cool-down are not
stored, so a session is judged only on the controlled part. Pace is raw (not grade-adjusted); net elevation per
interval is returned so a hilly interval can be recognised. Pure stdlib.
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


def _session_names(athlete: Path):
    """activity_id -> name from the activity cache (for the table); missing cache is fine."""
    names = {}
    path = athlete / "activity-cache.csv"
    if path.exists():
        with open(path, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                names[r["activity_id"]] = r["name"]
    return names


def build_sessions(athlete: Path):
    path = athlete / "interval-splits.csv"
    if not path.exists():
        return None
    laps = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if _num(r.get("duration_s")) and _num(r.get("distance_m")):
                laps.setdefault(r["activity_id"], []).append(r)
    names = _session_names(athlete)
    out = []
    for aid, rows in laps.items():
        rows.sort(key=lambda r: int(r["lap_number"]))
        groups, prev = [], None
        for r in rows:
            if prev is None or int(r["lap_number"]) != prev + 1:
                groups.append([])
            groups[-1].append(r)
            prev = int(r["lap_number"])
        intervals = []
        for g in groups:
            dist = sum(float(r["distance_m"]) for r in g)
            dur = sum(float(r["duration_s"]) for r in g)
            intervals.append({
                "dist": round(dist), "dur": round(dur),
                "pace": round(dur / dist * 1000, 1),
                "hr": round(sum(float(r["avg_hr"]) * float(r["duration_s"]) for r in g) / dur, 1),
                "net_elev": round(sum(float(r["elevation_gain_m"]) - float(r["elevation_loss_m"]) for r in g), 1),
            })
        dist = sum(i["dist"] for i in intervals)
        dur = sum(i["dur"] for i in intervals)
        out.append({
            "id": aid, "date": rows[0]["date"], "kind": rows[0]["kind"], "name": names.get(aid, ""),
            "n": len(intervals), "work_s": dur, "pace": round(dur / dist * 1000, 1),
            "hr": round(sum(i["hr"] * i["dur"] for i in intervals) / dur, 1),
            "intervals": intervals,
        })
    out.sort(key=lambda t: t["date"])
    return out or None


if __name__ == "__main__":
    import json
    from resolve_athlete import resolve
    print(json.dumps({"tests": build(resolve()), "sessions": build_sessions(resolve())}, ensure_ascii=False, indent=1))
