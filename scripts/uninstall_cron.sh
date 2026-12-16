#!/usr/bin/env bash
# Remove the daily JobApply cron job installed by scripts/install_cron.sh.
set -euo pipefail

if ! command -v crontab >/dev/null 2>&1; then
  echo "crontab not found; nothing to remove." >&2
  exit 0
fi

EXISTING="$(crontab -l 2>/dev/null || true)"
CLEANED="$(printf '%s\n' "$EXISTING" | awk '
  /^# jobapply-daily-start$/ {skip=1; next}
  /^# jobapply-daily-end$/ {skip=0; next}
  !skip {print}
')"

if [ "$EXISTING" = "$CLEANED" ]; then
  echo "No JobApply cron block found; nothing changed."
  exit 0
fi

printf '%s\n' "$CLEANED" | crontab -
echo "Removed daily JobApply cron job."
