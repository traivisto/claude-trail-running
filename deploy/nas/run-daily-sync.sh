#!/bin/sh
# Daily activity-cache sync + dashboard rebuild. Run by DSM Task Scheduler (user root), e.g. 06:30.
# Place this file in /volume1/docker/coach/ next to compose.yaml. The exit code is passed through, so
# Task Scheduler's "only when the script terminates abnormally" email works as a failure alert.
#
#   run-daily-sync.sh              the athlete from COACH_ATHLETE_ID in ./.env
#   run-daily-sync.sh <athlete-id> that athlete (folder name under athletes/); schedule one task per athlete
cd /volume1/docker/coach || exit 1

ID="$1"
case "$ID" in
  "") ID_ARGS=""; TAG="" ;;
  *[!A-Za-z0-9_-]*) echo "invalid athlete id: $ID" >&2; exit 2 ;;
  *) ID_ARGS="-e COACH_ATHLETE_DIR=/workspace/athletes/$ID"; TAG=" [$ID]" ;;
esac

# ATHLETE_DIR is resolved inside the container from $COACH_ATHLETE_DIR (set by compose or by -e above).
PROMPT='Run the activity-cache-updater skill (read /workspace/activity-cache-updater/SKILL.md). Resolve ATHLETE_DIR as CLAUDE.md describes (the COACH_ATHLETE_DIR environment variable is set). Sync new Garmin activities into the cache; if any were added, also do the HR histogram step of that skill (scripts/hr_histogram.py), run the aerobic-efficiency-updater skill, do Step 4d of the skill (work intervals of structured [Coach] quality sessions into interval-splits.csv) and run scripts/update-dashboard.py as CLAUDE.md describes. If nothing is new, still run `python3 scripts/hr_histogram.py missing --since <14 days ago>` and add any histograms it lists (a chat run may have synced the cache without them), and rebuild the dashboard if you added any; otherwise change nothing. Report briefly what you did.'

# flock: the Telegram chat run may sync the cache too; both take ATHLETE_DIR/.cache-sync.lock (waits up to 15 min).
LOCK=/workspace/athletes/${ID:-$(sed -n 's/^COACH_ATHLETE_ID=//p' .env)}/.cache-sync.lock
OUT=$(/usr/local/bin/docker compose run --rm -T $ID_ARGS coach flock -w 900 "$LOCK" claude -p "$PROMPT" \
  --mcp-config /etc/coach/mcp.json \
  --allowedTools "Read,Glob,Grep,Edit,Write,Bash(python3 scripts/update-dashboard.py:*),Bash(python3 scripts/hr_histogram.py:*),Bash(python3 scripts/resolve_athlete.py:*),mcp__garmin,mcp__oura" \
  --max-turns 40 </dev/null 2>&1)
RC=$?

{ echo "=== $(TZ=Europe/Helsinki date '+%Y-%m-%d %H:%M:%S')$TAG exit=$RC"; echo "$OUT"; } >> logs/daily-sync.log
echo "$OUT"
exit $RC
