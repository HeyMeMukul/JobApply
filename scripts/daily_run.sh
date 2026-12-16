#!/usr/bin/env bash
# Run one full autonomous JobApply cycle (used manually and by cron).
#
# Works with either OpenCode or the Antigravity CLI (agy):
#   JOBAPPLY_AGENT_CLI=auto      (default) prefer opencode if installed, else agy
#   JOBAPPLY_AGENT_CLI=opencode  force OpenCode
#   JOBAPPLY_AGENT_CLI=agy       force Antigravity CLI
#
# - Prevents overlapping runs with a lock.
# - Logs output to data/logs/daily_YYYY-MM-DD.log.
# - Respects all flags in data/config.json (never changes them).
#
# Env overrides:
#   JOBAPPLY_DAILY_TIMEOUT  seconds before the run is killed (default 5400)
#   JOBAPPLY_OPENCODE_BIN   path to the opencode binary
#   JOBAPPLY_AGY_BIN        path to the agy binary
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export PATH="$HOME/.opencode/bin:$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin:$PATH"

mkdir -p "$ROOT/data/logs"
LOG="$ROOT/data/logs/daily_$(date +%Y-%m-%d).log"
LOCK="$ROOT/data/.daily_run.lock"

log() {
  printf '[%s] %s\n' "$(date -Is)" "$*" | tee -a "$LOG"
}

if command -v flock >/dev/null 2>&1; then
  exec 9>"$LOCK"
  if ! flock -n 9; then
    log "Another daily run is already active; exiting."
    exit 0
  fi
else
  LOCKDIR="$ROOT/data/.daily_run.lock.d"
  if ! mkdir "$LOCKDIR" 2>/dev/null; then
    log "Another daily run is already active (lock dir exists); exiting."
    exit 0
  fi
  trap 'rmdir "$LOCKDIR" 2>/dev/null || true' EXIT
fi

if [ ! -f "$ROOT/data/config.json" ]; then
  log "ERROR: data/config.json not found in $ROOT"
  exit 1
fi

if [ ! -f "$ROOT/.creds.sh" ]; then
  log "WARN: .creds.sh not found; email notifications and real outreach will be skipped."
fi

# --- choose agent CLI ---
CLI_PREF="${JOBAPPLY_AGENT_CLI:-auto}"
OPENCODE_BIN="${JOBAPPLY_OPENCODE_BIN:-$(command -v opencode || true)}"
AGY_BIN="${JOBAPPLY_AGY_BIN:-$(command -v agy || true)}"
if [ -z "$OPENCODE_BIN" ] && [ -x "$HOME/.opencode/bin/opencode" ]; then
  OPENCODE_BIN="$HOME/.opencode/bin/opencode"
fi
if [ -z "$AGY_BIN" ] && [ -x "$HOME/.local/bin/agy" ]; then
  AGY_BIN="$HOME/.local/bin/agy"
fi

CHOSEN=""
case "$CLI_PREF" in
  opencode)
    if [ -n "$OPENCODE_BIN" ] && [ -x "$OPENCODE_BIN" ]; then CHOSEN="opencode"; fi
    ;;
  agy|antigravity)
    if [ -n "$AGY_BIN" ] && [ -x "$AGY_BIN" ]; then CHOSEN="agy"; fi
    ;;
  auto)
    if [ -n "$OPENCODE_BIN" ] && [ -x "$OPENCODE_BIN" ]; then
      CHOSEN="opencode"
    elif [ -n "$AGY_BIN" ] && [ -x "$AGY_BIN" ]; then
      CHOSEN="agy"
    fi
    ;;
  *)
    log "ERROR: invalid JOBAPPLY_AGENT_CLI='$CLI_PREF' (use auto, opencode, or agy)"
    exit 1
    ;;
esac

if [ -z "$CHOSEN" ]; then
  log "ERROR: no supported agent CLI found (looked for opencode and agy). Install OpenCode or Antigravity CLI, or set JOBAPPLY_AGENT_CLI/JOBAPPLY_OPENCODE_BIN/JOBAPPLY_AGY_BIN."
  exit 1
fi

PROMPT="Run one full autonomous daily job application cycle in this repository. Read data/config.json first and follow agent/orchestrator.md exactly. Run the stages allowed by config: profile-builder (only if data/profile.json is missing or stale), discoverer (if auto_discover), job-scout, matcher, tailor, applier, tracker, linkedin-researcher (if linkedin_research), and emailer (if email_notifications). Enforce every hard rule: no fabrication, CAPTCHA/login-wall hard stop, dry_run and daily caps, no duplicate submissions, outreach_dry_run and daily outreach cap, never expose credentials. Write the cycle summary to data/last_cycle_summary.md and have the emailer include it. End with the full cycle summary."

TIMEOUT="${JOBAPPLY_DAILY_TIMEOUT:-5400}"

log "Starting daily JobApply cycle via $CHOSEN (timeout ${TIMEOUT}s)"
set +e
if [ "$CHOSEN" = "opencode" ]; then
  if command -v timeout >/dev/null 2>&1; then
    timeout "$TIMEOUT" "$OPENCODE_BIN" run \
      --agent job-orchestrator \
      --auto \
      --archived \
      --title "Daily job cycle $(date +%F)" \
      "$PROMPT" >> "$LOG" 2>&1
    STATUS=$?
  else
    "$OPENCODE_BIN" run \
      --agent job-orchestrator \
      --auto \
      --archived \
      --title "Daily job cycle $(date +%F)" \
      "$PROMPT" >> "$LOG" 2>&1
    STATUS=$?
  fi
else
  # Antigravity CLI (agy) headless mode. --mode auto + --dangerously-skip-permissions
  # lets the unattended cron job run tools without prompts; all safety caps come
  # from data/config.json and the repo rules in AGENTS.md/.agents/rules/jobapply.md.
  if command -v timeout >/dev/null 2>&1; then
    timeout "$TIMEOUT" "$AGY_BIN" -p "$PROMPT" \
      --mode auto \
      --dangerously-skip-permissions \
      --print-timeout 0s \
      --output-format text >> "$LOG" 2>&1
    STATUS=$?
  else
    "$AGY_BIN" -p "$PROMPT" \
      --mode auto \
      --dangerously-skip-permissions \
      --print-timeout 0s \
      --output-format text >> "$LOG" 2>&1
    STATUS=$?
  fi
fi
set -e

if [ "$STATUS" -eq 0 ]; then
  log "Daily JobApply cycle finished successfully via $CHOSEN. Log: $LOG"
else
  log "Daily JobApply cycle failed with exit code $STATUS via $CHOSEN. Log: $LOG"
fi
exit "$STATUS"
