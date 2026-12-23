---
name: aerobic-efficiency-updater
description: >
  Fetches split-level data for standard-route aerobic efficiency tests
  ("Vakioreittitesti" / "tehokkuustesti") and appends them to
  aerobic-efficiency-splits.csv for scripts/route_test.py. Use after updating
  activity-cache.csv. Never re-fetches activities already in the splits cache.
  (Ordinary road runs are no longer fetched: the dashboard's aerobic efficiency
  chart was removed 23.12.2026, too noisy to interpret.)
---

# Aerobic Efficiency Updater

Fetch Garmin splits for standard-route aerobic efficiency tests not yet in the
splits cache, and append them to `aerobic-efficiency-splits.csv`.

---

## Step 0: Resolve athlete directory

Resolve **ATHLETE_DIR** as defined in `CLAUDE.md` → "Athlete directory": `$COACH_ATHLETE_DIR` if set, otherwise Glob `athletes/*/athlete-profile.md` (exactly one match → its directory; several → ask which athlete). Do not use bash `find`.

---

## Step 1: Find qualifying activities not yet cached

Read `ATHLETE_DIR/activity-cache.csv` and filter for activities, **regardless of modality, hill flag and distance**, whose `name` contains "Vakioreittitesti" or "tehokkuustesti" (case-insensitive). These are the standard-route aerobic efficiency tests (often recorded as trail running); their splits feed `scripts/route_test.py` (climb-part analysis). Ordinary road runs are **not** fetched (the old dashboard chart that used them was removed 23.12.2026; existing rows in the splits cache stay).

Read `ATHLETE_DIR/aerobic-efficiency-splits.csv` and collect all unique `activity_id` values already present.

After analysing such a test with `scripts/route_test.py <id>`: if it does not find 6 loops (lap button pressed wrongly or not at all), fetch `get_activity_fit_data` with `include_records=true` (saved to a file, never read into context) and run `python3 scripts/route_test.py --fit <saved file>`; it rebuilds the loops from the GPS track (start point saved in `ATHLETE_DIR/route-test-start.txt`).

Subtract: qualifying activities whose `activity_id` is NOT in the splits cache are the **targets**.

Report: "Found N qualifying activities. M already cached. Fetching splits for K new ones."

If K is 0, report "Splits cache is up to date." and stop.

---

## Step 2: Fetch splits for each target activity

For each target activity_id (as a **number**, not a string):

Call `mcp__garmin__get_activity_splits` with the numeric `activity_id`.

For each lap in the response, collect:
- `activity_id` (the number)
- `lap_number`
- `distance_meters` → `distance_m`
- `duration_seconds` → `duration_s`
- `avg_hr_bpm` → `avg_hr`
- `avg_speed_mps`
- `elevation_gain_meters` → `elevation_gain_m`
- `elevation_loss_meters` → `elevation_loss_m`

---

## Step 3: Append to splits cache

Append all new lap rows to `ATHLETE_DIR/aerobic-efficiency-splits.csv`.

The CSV columns are:
```
activity_id,lap_number,distance_m,duration_s,avg_hr,avg_speed_mps,elevation_gain_m,elevation_loss_m
```

Use the **Write** tool to append (read current contents first, then write the full file with new rows added at the end). Do not re-write rows for activities already in the cache.

---

## Step 4: Run scripts/update-dashboard.py

After the cache is updated, run:
```bash
python scripts/update-dashboard.py --athlete-dir <ATHLETE_DIR>   # from the workspace root; python3 on Linux
```

This recomputes all efficiency scores from the cached splits and regenerates the dashboard.

---

## Notes

- `activity_id` in Garmin MCP calls must always be a **number** (integer), not a string.
- The splits cache intentionally stores all laps, not just qualifying ones — filtering happens in `scripts/update-dashboard.py` at score computation time, so zone definition changes don't require re-fetching.
- Garmin `get_activity_splits` returns auto-lap (1 km) splits. Sub-400m laps are kept in the cache but filtered out during score computation.
- Temperature data is not currently included; add `temperature_c` column in a future iteration if needed.
