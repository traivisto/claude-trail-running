#!/usr/bin/env python3
"""
program_dashboard.py
────────────────────
Builds the data for the dashboard's Program tab (imported by update-dashboard.py).

Inputs (all in ATHLETE_DIR):
  * training-program.md  - the machine-readable "Program Config" block (see setup-template/training-program.md)
  * activity-cache.csv   - weekly aggregates, same definitions as program_health.py
  * events-log.md        - health / travel / sickness lines are shown as tooltips on the week (never used to
                           colour anything: the log is free text and too ambiguous for that)
  * athlete-profile.md   - Athlete Config (HR zones for the grey-zone count)

build() returns a JSON-serialisable dict, or None when there is no Program Config (the tab then shows a hint).
It judges nothing: colours are chosen in the dashboard JS from the counts and the thresholds returned here.
Pure stdlib, no network, writes nothing.
"""

import re
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from program_health import (  # noqa: E402
    QUALITY_PURPOSES, RUN, athlete_config, f, hi, is_quality, load_rows,
)

NOTE_KINDS = ("SICK", "CLEARED", "HEALTH", "TRAVEL")


def _range(text):
    nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", text or "")]
    return [nums[0], nums[-1]] if nums else None


def _d(text):
    return datetime.strptime(text.strip(), "%Y-%m-%d").date()


def parse_config(athlete: Path):
    """Parse the fenced block under '## Program Config' in training-program.md. Repeated keys are collected."""
    path = athlete / "training-program.md"
    if not path.exists():
        return None
    m = re.search(r"## Program Config.*?```(.*?)```", path.read_text(encoding="utf-8"), re.S)
    if not m:
        return None
    cfg = defaultdict(list)
    for line in m.group(1).splitlines():
        k, sep, v = line.partition(":")
        if sep and v.strip():
            cfg[k.strip()].append(v.strip())
    if not cfg.get("start"):
        return None
    return cfg


def events_by_week(athlete: Path):
    """{monday: [note]} from events-log.md (lines 'DATE  TYPE  note' or 'DATE | TYPE | note')."""
    path = athlete / "events-log.md"
    out = defaultdict(list)
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"(\d{4}-\d{2}-\d{2})\s*\|?\s*([A-Za-z_]+)\s*\|?\s*(.*)", line)
        if not m or m.group(2).upper() not in NOTE_KINDS:
            continue
        d = _d(m.group(1))
        out[d - timedelta(days=d.weekday())].append(f"{d.day}.{d.month}. {m.group(2).lower()}: {m.group(3)[:60]}")
    return out


def build(athlete: Path, today: date):
    cfg = parse_config(athlete)
    if cfg is None:
        return None
    start = _d(cfg["start"][0])
    checkpoint = _d(cfg["checkpoint"][0]) if cfg.get("checkpoint") else None
    normal = _range((cfg.get("normal_run_min") or [""])[0])
    deload_rng = _range((cfg.get("deload_run_min") or [""])[0])
    deloads = {_d(x) for x in cfg.get("deload", [])}
    blocks = []
    for b in cfg.get("block", []):
        parts = [p.strip() for p in b.split("|")]
        if len(parts) == 3:
            blocks.append({"start": parts[0], "end": parts[1], "name": parts[2]})
    disrupted = {}
    for dline in cfg.get("disrupted", []):
        parts = [p.strip() for p in dline.split("|", 1)]
        if len(parts) == 2:
            disrupted[_d(parts[0])] = parts[1]
    milestones = []
    for mline in cfg.get("milestone", []):
        parts = [p.strip() for p in mline.split("|", 1)]
        if len(parts) == 2:
            milestones.append({"date": parts[0], "label": parts[1]})

    rows = load_rows(athlete)
    acfg = athlete_config(athlete)
    z2_max, z3_max = hi(acfg.get("hr_zone_z2_range")), hi(acfg.get("hr_zone_z3_range"))
    grey_lo = (z2_max - 4) if z2_max is not None else None
    ev = events_by_week(athlete)

    by_week = defaultdict(list)
    for r in rows:
        by_week[r["_d"] - timedelta(days=r["_d"].weekday())].append(r)

    this_mon = today - timedelta(days=today.weekday())
    mon = start - timedelta(days=start.weekday())
    weeks = []
    while mon <= this_mon and mon <= (checkpoint or this_mon):
        W = by_week.get(mon, [])
        run = [r for r in W if r["modality"] in RUN]
        longest = max(run, key=lambda r: f(r["duration_min"]), default=None)
        grey = (sum(1 for r in run if r["purpose"] not in QUALITY_PURPOSES
                    and grey_lo <= f(r["avg_hr"]) <= z3_max) if grey_lo is not None and z3_max is not None else None)
        block = next((b["name"] for b in blocks if b["start"] <= mon.isoformat() <= b["end"]), "")
        # a week that starts before the program's first Monday is not counted as program time
        weeks.append({
            "mon": mon.isoformat(),
            "run_min": round(sum(f(r["duration_min"]) for r in run)),
            "run_km": round(sum(f(r["distance_km"]) for r in run), 1),
            "long_min": round(f(longest["duration_min"])) if longest else 0,
            "long_km": round(f(longest["distance_km"]), 1) if longest else 0,
            "quality": sum(is_quality(r) for r in W),
            "strength": sum(r["modality"] == "Gym / strength" for r in W),
            "grey": grey,
            "dplus": round(sum(f(r["elevation_m"]) for r in W)),
            "deload": mon in deloads,
            "current": mon == this_mon,
            "block": block,
            "disrupted": disrupted.get(mon),
            "notes": ev[mon][:3],
            "notes_more": max(0, len(ev[mon]) - 3),
        })
        mon += timedelta(days=7)

    months = defaultdict(float)
    for r in rows:
        if r["_d"] >= start:
            months[r["_d"].strftime("%Y-%m")] += f(r["elevation_m"])

    return {
        "name": (cfg.get("program_name") or ["Program"])[0],
        "start": start.isoformat(),
        "checkpoint": checkpoint.isoformat() if checkpoint else None,
        "total_weeks": ((checkpoint - start).days + 1 + 6) // 7 if checkpoint else None,
        "normal": normal,
        "deload_band": deload_rng,
        "band_note": (cfg.get("band_note") or [""])[0],
        "long_run_min": float((cfg.get("long_run_min") or ["90"])[0]),
        "dplus_month": _range((cfg.get("dplus_month_m") or [""])[0]),
        "quality_per_week": float((cfg.get("quality_per_week") or ["1"])[0]),
        "strength_per_week": float((cfg.get("strength_per_week") or ["1"])[0]),
        "blocks": blocks,
        "milestones": milestones,
        "weeks": weeks,
        "months": [{"m": k, "dplus": round(v)} for k, v in sorted(months.items())],
    }


if __name__ == "__main__":
    import json
    from resolve_athlete import resolve
    data = build(resolve(), date.today())
    print(json.dumps(data, ensure_ascii=False, indent=1) if data else "no Program Config")
