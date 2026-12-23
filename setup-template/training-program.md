# [Program name]
### [Athlete] | [start date] – [end date / checkpoint]

> Template for the `training-program` skill. Fill every section; each number needs a unit and scope.
> Volume targets are **running minutes per week** (Trail + Road running), not km.


## Program Config
> Machine-readable block read by `scripts/update-dashboard.py` (Program tab). Fill it in when the program is written and keep it in sync on every revision. `deload` = Monday of a planned deload week (repeat the key); `block` = start | end | name; `milestone` = date | label; `disrupted` = Monday | reason (a week shown grey and not judged: illness, travel, injury). Without this block the Program tab shows a hint instead of data.

```
program_name:       [Program name]
start:              YYYY-MM-DD
checkpoint:         YYYY-MM-DD
normal_run_min:     [low]–[high]
deload_run_min:     [low]–[high]
long_run_min:       [minutes that count as a long run]
dplus_month_m:      [low]–[high]
quality_per_week:   1
strength_per_week:  1
deload:             YYYY-MM-DD
block:              YYYY-MM-DD | YYYY-MM-DD | [Block name]
disrupted:          YYYY-MM-DD | [Reason, optional]
milestone:          YYYY-MM-DD | [Test or milestone]
```

## Goals
- **Primary:** [goal] — measured by [instrument/test]
- **Secondary:** [goal] — measured by [instrument/test]
- **Not a goal of this program:** [e.g. race readiness]

## Race situation
[Race chosen / option (date, distance, decision deadline) / none. Latest start for a 16–20 week build.]

## Capacity and volume
| | Normal week | Deload week |
|---|---|---|
| Running time (min/wk) | [min–max] | [min–max] |
| Long run | [min] | |
| Total training hours | context only | |

## Weekly structure
[Day-by-day pattern, rest days, strength frequency and session length (min).]
Deload week contains: [which sessions stay, e.g. quality at reduced volume or dropped; strength; long run length.]

## Protected sessions and minimum week
[What stays when time or health is short.]

## Other sports and season rules
- Other sports: [which sessions they may replace / may not; effect on the running-minute target]
- Season rules: [e.g. winter: ice, darkness, indoor quality; adjusted minutes]

## Illness and travel rules
[Easy only when ill; no catching up missed quality; how long a test may slip before it is dropped.]

## Blocks
### Block 1 · [name] — [d.m.–d.m.]
[Purpose, key session, volume in running minutes.]
- Week N (d.m.–d.m.) deload, [min] min.  <!-- parsed by scripts/program_health.py; always write the start month -->

## Known disruptions
[Named windows (travel, camps, exams) with adjusted expectations, or "none". May also sit under Current Position → Open items.]

## Test calendar
| Date | Test | Measures | Where / how recorded |
|---|---|---|---|

Baseline plan: [a baseline missed in week N is done in N+1 or dropped explicitly]
Test-week rule: [a maximal test replaces that week's quality session (default); strength spacing before the test, e.g. ≥ 72 h before a standard-route test, and which tests it applies to.]

## Checkpoint
[Date; what is decided there.]

## Scored areas (program-health-check)
[List of areas that may be scored in this phase; anything not listed is not scored.]

## Current Position
**Last updated:** [date]

| | |
|--|--|
| **Program** | |
| **Block** | |
| **Next race** | |
| **Open items** | |
| **On a race decision** | |
