#!/usr/bin/env bash
# Install/update a daily cron job that runs scripts/daily_run.sh.
#
# Usage: ./scripts/install_cron.sh [HH:MM] [auto|opencode|agy]
#   HH:MM in local machine time (24h), default 09:00
#   CLI selection: auto (default), opencode, or agy (Antigravity CLI)
# Remove with: ./scripts/uninstall_cron.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TIME="${1:-09:00}"
CLI="${2:-auto}"

if ! [[ "$TIME" =~ ^([01]?[0-9]|2[0-3]):[0-5][0-9]$ ]]; then
  echo "ERROR: time must be HH:MM (24-hour), e.g. 09:00 or 21:30" >&2
  exit 1
fi

case "$CLI" in
  auto|opencode|agy) ;;
  *)
    echo "ERROR: CLI must be auto, opencode, or agy (got: $CLI)" >&2
    exit 1
    ;;
esac

if ! command -v crontab >/dev/null 2>&1; then
  echo "ERROR: crontab not found. Install cron (e.g. sudo apt install cron) or use a systemd timer / Antigravity /schedule." >&2
  exit 1
fi

HOUR="${TIME%%:*}"
MIN="${TIME##*:}"
HOUR="$((10#$HOUR))"
MIN="$((10#$MIN))"

mkdir -p "$ROOT/data/logs"
CRON_CMD="JOBAPPLY_AGENT_CLI=$CLI \"$ROOT/scripts/daily_run.sh\" >> \"$ROOT/data/logs/cron.log\" 2>&1"
CRON_EXPR="$MIN $HOUR * * * $CRON_CMD"

EXISTING="$(crontab -l 2>/dev/null || true)"
CLEANED="$(printf '%s\n' "$EXISTING" | awk '
  /^# jobapply-daily-start$/ {skip=1; next}
  /^# jobapply-daily-end$/ {skip=0; next}
  !skip {print}
')"

{
  if [ -n "$CLEANED" ]; then
    printf '%s\n' "$CLEANED"
  fi
  echo "# jobapply-daily-start"
  echo "$CRON_EXPR"
  echo "# jobapply-daily-end"
} | crontab -

echo "Installed daily JobApply cron job (local time $TIME, CLI=$CLI):"
echo "  $CRON_EXPR"
echo "Logs: $ROOT/data/logs/daily_YYYY-MM-DD.log and $ROOT/data/logs/cron.log"
echo "Check with: crontab -l"
