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

The splits cache is filled by the aerobic-efficiency-updater skill (qualifying road runs). A test that
is not in it needs its splits added first. Pure stdlib.
"""

import csv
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
    print(f"\nActivity {activity_id}: {len(loops)} loops found" + ("" if len(loops) == 6 else "  ⚠ expected 6, check the laps"))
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


def main() -> int:
    args = sys.argv[1:]
    athlete = Path(args[args.index("--athlete-dir") + 1]) if "--athlete-dir" in args else None
    min_hr = float(args[args.index("--min-hr") + 1]) if "--min-hr" in args else 134.0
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
