#!/usr/bin/env python3
"""
route_test.py
─────────────
Analyses a "standard route" aerobic efficiency test (fixed route, fixed HR band, ~1.28 km hill loops)
from the per-lap splits in ATHLETE_DIR/aerobic-efficiency-splits.csv (columns: activity_id,
lap_number, distance_m, duration_s, avg_hr, avg_speed_mps, elevation_gain_m, elevation_loss_m).

Why: the loop is a climb followed by a steep descent. Heart rate is held, so the aerobic signal is in
the climb part; the descent depends on legs, technique and surface (and ice). Total time also carries
lap-button length noise. So the headline numbers here are the climb part's pace (s/km) and the drift
over the loops, and the descent is reported separately.

Loop detection: the watch auto-splits every 1000 m, and the lap button closes the rest of the loop, so
a loop = one ~1000 m split (climb part, HR at or above --min-hr) followed by one 200-400 m lap
(descent part). The warm-up and the cool-down do not match (HR below the band, other lap lengths);
only the first unbroken run of matching pairs is used.

    python3 scripts/route_test.py <activity_id> [<activity_id> ...] [--min-hr 134] [--athlete-dir <dir>]
    python3 scripts/route_test.py --fit <fit-data.json> [--start LAT,LON] [--min-hr 134]
    python3 scripts/route_test.py --compare LABEL=<fit-data.json>[=NOTE] [LABEL=... ...]

The splits cache is filled by the aerobic-efficiency-updater skill (qualifying road runs). A test that
is not in it needs its splits added first.

GPS mode (--fit): use when the lap button was pressed wrongly or not at all (the lap-based mode then
finds fewer than 6 loops). It reads the per-second records saved by `get_activity_fit_data` with
include_records=true (position, distance, HR, altitude) and ignores laps completely. The loop start is
found from the track: a point that the track returns to again and again with a loop length of
1200-1400 m (the cool-down and warm-up drop out by the HR filter). Among several candidate points on
the loop, the one with the lowest altitude is taken as the start (the loop is a climb followed by a
descent back to the start); pass --start LAT,LON to override, the detected start is printed. A verified start (e.g. the point where the lap button was pressed correctly) can be saved in ATHLETE_DIR/route-test-start.txt as `LAT,LON`; it is used when present and is more exact than the detection. The climb
part is the first 1000 m of each loop, the rest is the descent, as in the lap-based mode.

Comparison (--compare): runs the GPS analysis for several tests (oldest first) and prints one table:
climb pace and HR, first and last loop, drift, total time, and the change against the first test.
NOTE is free text shown in the last column, typically the weather (Garmin `get_activity_weather`:
temperature, wind), which the script cannot fetch itself. Example:
    --compare "27.5.=fit1.json=12 °C, wind 13" "6.12.=fit4.json=4 °C (feels -1), wind 13"
Pure stdlib.
"""

import csv
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from resolve_athlete import resolve  # noqa: E402

CLIMB_M = (900, 1100)
DESCENT_M = (200, 400)


def load_laps(athlete: Path, activity_id: str):
    laps = []
    with open(athlete / "aerobic-efficiency-splits.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["activity_id"] == activity_id:
                laps.append({k: float(r[k]) for k in r if k != "activity_id"})
    return sorted(laps, key=lambda x: x["lap_number"])


def find_loops(laps, min_hr):
    loops, i = [], 0
    while i + 1 < len(laps):
        c, d = laps[i], laps[i + 1]
        ok = (CLIMB_M[0] <= c["distance_m"] <= CLIMB_M[1] and c["avg_hr"] >= min_hr
              and DESCENT_M[0] <= d["distance_m"] <= DESCENT_M[1])
        if ok:
            loops.append((c, d))
            i += 2
        elif loops:
            break
        else:
            i += 1
    return loops


def mmss(s):
    return f"{int(s) // 60}:{int(round(s)) % 60:02d}"


def analyse(athlete: Path, activity_id: str, min_hr: float):
    laps = load_laps(athlete, activity_id)
    if not laps:
        print(f"{activity_id}: no splits in aerobic-efficiency-splits.csv (add them first).")
        return
    loops = find_loops(laps, min_hr)
    report(activity_id, loops, "laps")


def report(activity_id, loops, source):
    print(f"\nActivity {activity_id}: {len(loops)} loops found ({source})" + ("" if len(loops) == 6 else "  ⚠ expected 6, check the laps (or try --fit)"))
    if not loops:
        return
    print("loop  climb time  climb s/km  climb HR  climb +m/-m   descent s  loop m")
    for n, (c, d) in enumerate(loops, 1):
        print(f"{n:>4}  {mmss(c['duration_s']):>10}  {c['duration_s'] / c['distance_m'] * 1000:>10.0f}  "
              f"{c['avg_hr']:>8.0f}  {c['elevation_gain_m']:>4.0f}/{c['elevation_loss_m']:<4.0f}"
              f"  {d['duration_s']:>10.0f}  {c['distance_m'] + d['distance_m']:>6.0f}")
    ct = sum(c["duration_s"] for c, _ in loops)
    cd = sum(c["distance_m"] for c, _ in loops)
    dt = sum(d["duration_s"] for _, d in loops)
    hr = sum(c["avg_hr"] * c["duration_s"] for c, _ in loops) / ct
    p = [c["duration_s"] / c["distance_m"] * 1000 for c, _ in loops]
    print(f"climb part total {mmss(ct)} over {cd:.0f} m = {ct / cd * 1000:.0f} s/km at avg HR {hr:.0f}")
    print(f"descent part total {mmss(dt)} ({dt / (ct + dt) * 100:.0f} % of loop time); test total {mmss(ct + dt)}")
    if len(p) > 1:
        print(f"drift (climb s/km, last loop vs first): {(p[-1] / p[0] - 1) * 100:+.1f} %")


# ── GPS mode ────────────────────────────────────────────────────────────────────────────────────────
LOOP_M = (1200, 1400)
NEAR_M, FAR_M = 25, 100


def _dist(a, b):
    la, lb = math.radians(a["lat_deg"]), math.radians(b["lat_deg"])
    x = math.radians(b["lon_deg"] - a["lon_deg"]) * math.cos((la + lb) / 2)
    return 6371000 * math.hypot(x, lb - la)


def load_records(path):
    from datetime import datetime
    d = json.load(open(path, encoding="utf-8"))
    recs = d["records"] if isinstance(d, dict) else d
    recs = [r for r in recs if None not in (r.get("lat_deg"), r.get("lon_deg"), r.get("distance_m"),
                                            r.get("heart_rate_bpm"), r.get("altitude_m"))]
    t0 = datetime.strptime(recs[0]["timestamp"], "%Y-%m-%d %H:%M:%S")
    for r in recs:
        r["s"] = (datetime.strptime(r["timestamp"], "%Y-%m-%d %H:%M:%S") - t0).total_seconds()
    return recs


def passes_through(recs, point):
    """Records where the track passes `point` (closest record of each visit; a new visit needs the
    track to have been > FAR_M away in between)."""
    out, best, was_far = [], None, True
    for r in recs:
        d = _dist(point, r)
        if d <= NEAR_M and was_far:
            if best is None or d < best[0]:
                best = (d, r)
        else:
            if best is not None:
                out.append(best[1])
                best, was_far = None, False
            if d > FAR_M:
                was_far = True
    if best is not None:
        out.append(best[1])
    return out


def _part(seg):
    dt = seg[-1]["s"] - seg[0]["s"]
    hr = sum(seg[i]["heart_rate_bpm"] * (seg[i + 1]["s"] - seg[i]["s"]) for i in range(len(seg) - 1)) / dt
    up = sum(max(0, seg[i + 1]["altitude_m"] - seg[i]["altitude_m"]) for i in range(len(seg) - 1))
    down = sum(max(0, seg[i]["altitude_m"] - seg[i + 1]["altitude_m"]) for i in range(len(seg) - 1))
    return {"distance_m": seg[-1]["distance_m"] - seg[0]["distance_m"], "duration_s": dt, "avg_hr": hr,
            "elevation_gain_m": up, "elevation_loss_m": down}


def loops_from_passes(recs, passes, min_hr):
    """Longest unbroken run of consecutive passes that form a loop (right length, climb HR in band)."""
    best, cur = [], []
    for a, b in zip(passes, passes[1:]):
        seg = [r for r in recs if a["s"] <= r["s"] <= b["s"]]
        length = b["distance_m"] - a["distance_m"]
        loop = None
        if LOOP_M[0] <= length <= LOOP_M[1]:
            k = next((i for i, r in enumerate(seg) if r["distance_m"] - a["distance_m"] >= 1000), None)
            if k:
                climb, descent = _part(seg[:k + 1]), _part(seg[k:])
                if climb["avg_hr"] >= min_hr:
                    loop = (climb, descent)
        if loop:
            cur.append(loop)
            if len(cur) > len(best):
                best = cur[:]
        else:
            cur = []
    return best


def find_loops_gps(recs, min_hr, start=None):
    if start:
        point = {"lat_deg": start[0], "lon_deg": start[1]}
        return point, loops_from_passes(recs, passes_through(recs, point), min_hr)
    best = None  # (n_loops, -median altitude at passes, point, loops)
    for cand in recs[::10]:
        passes = passes_through(recs, cand)
        if len(passes) < 3:
            continue
        loops = loops_from_passes(recs, passes, min_hr)
        if not loops:
            continue
        alts = sorted(r["altitude_m"] for r in passes)
        key = (len(loops), -alts[len(alts) // 2])
        if best is None or key > best[0]:
            best = (key, cand, loops)
    if best is None:
        return None, []
    return best[1], best[2]


def analyse_fit(path, min_hr, start):
    recs = load_records(path)
    point, loops = find_loops_gps(recs, min_hr, start)
    if point:
        print(f"detected loop start: {point['lat_deg']:.6f},{point['lon_deg']:.6f} (override with --start LAT,LON)")
    report(Path(path).stem, loops, "GPS")


def summarize(loops):
    ct = sum(c["duration_s"] for c, _ in loops)
    cd = sum(c["distance_m"] for c, _ in loops)
    dt = sum(d["duration_s"] for _, d in loops)
    pace = [c["duration_s"] / c["distance_m"] * 1000 for c, _ in loops]
    return {"n": len(loops), "pace": ct / cd * 1000, "hr": sum(c["avg_hr"] * c["duration_s"] for c, _ in loops) / ct,
            "first": pace[0], "last": pace[-1], "drift": (pace[-1] / pace[0] - 1) * 100,
            "total": ct + dt, "descent_avg": dt / len(loops)}


def compare(specs, min_hr, start):
    rows = []
    for spec in specs:
        label, _, rest = spec.partition("=")
        path, _, note = rest.partition("=")
        loops = find_loops_gps(load_records(path), min_hr, start)[1]
        if not loops:
            print(f"{label}: no loops found in {path}")
            continue
        rows.append((label, summarize(loops), note))
    if not rows:
        return
    base = rows[0][1]
    print(f"{'test':<8}{'loops':>6}{'climb s/km':>11}{'vs 1st':>8}{'HR':>5}{'loop 1':>8}{'last':>6}{'drift':>8}{'total':>8}{'descent s':>10}  note")
    for label, m, note in rows:
        delta = f"{(m['pace'] / base['pace'] - 1) * 100:+.1f} %" if m is not base else "-"
        warn = "" if m["n"] == 6 else " ⚠"
        print(f"{label:<8}{m['n']:>5}{warn:<1}{m['pace']:>11.0f}{delta:>8}{m['hr']:>5.0f}{m['first']:>8.0f}{m['last']:>6.0f}"
              f"{m['drift']:>+7.1f}%{mmss(m['total']):>8}{m['descent_avg']:>10.0f}  {note}")
    print("(pace = climb part s/km; loop 1 / last = first and last loop climb s/km; drift = last vs first loop)")


def main() -> int:
    args = sys.argv[1:]
    athlete = Path(args[args.index("--athlete-dir") + 1]) if "--athlete-dir" in args else None
    min_hr = float(args[args.index("--min-hr") + 1]) if "--min-hr" in args else 134.0
    if "--compare" in args:
        specs = [a for a in args[args.index("--compare") + 1:] if not a.startswith("--")]
        ref = (Path(args[args.index("--athlete-dir") + 1]) if "--athlete-dir" in args else resolve()) / "route-test-start.txt"
        start = tuple(float(x) for x in ref.read_text().strip().split(",")) if ref.exists() else None
        compare(specs, min_hr, start)
        return 0
    if "--fit" in args:
        start = None
        ref = (Path(args[args.index("--athlete-dir") + 1]) if "--athlete-dir" in args else resolve()) / "route-test-start.txt"
        if "--start" in args:
            start = tuple(float(x) for x in args[args.index("--start") + 1].split(","))
        elif ref.exists():
            start = tuple(float(x) for x in ref.read_text().strip().split(","))
            print(f"using the saved loop start from {ref.name}")
        analyse_fit(args[args.index("--fit") + 1], min_hr, start)
        return 0
    skip = {"--athlete-dir", "--min-hr"}
    ids = [a for i, a in enumerate(args) if a not in skip and (i == 0 or args[i - 1] not in skip)]
    if not ids:
        print(__doc__)
        return 1
    athlete = athlete or resolve()
    for activity_id in ids:
        analyse(athlete, activity_id, min_hr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
