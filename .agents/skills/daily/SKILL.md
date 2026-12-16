---
name: daily
description: "Sets up or runs JobApply daily automation: installs/removes the cron schedule via scripts/install_cron.sh, runs scripts/daily_run.sh manually, and explains Antigravity native scheduling (/schedule). Use when the user asks to automate the job search daily, schedule cycles, or run the daily job cycle."
---

# Daily automation

JobApply can run its full cycle automatically every day with `scripts/daily_run.sh`, which acquires a lock, logs to `data/logs/daily_YYYY-MM-DD.log`, and calls either OpenCode (`opencode run --agent job-orchestrator --auto --archived`) or the Antigravity CLI (`agy -p ... --dangerously-skip-permissions`).

## Setup

1. Review `data/config.json` — keep `dry_run: true` and `outreach_dry_run: true` until dry-run screenshots and email previews are reviewed. `data/config.json` is never modified by automation.
2. Optional: test email with `python3 scripts/notify_email.py --test` after filling `.creds.sh`.
3. Optional: log in to LinkedIn once in the Playwright browser profile if using LinkedIn research.
4. Install schedule (local machine time, 24h HH:MM):
   ```bash
   ./scripts/install_cron.sh 09:00        # auto-detects opencode or agy
   ./scripts/install_cron.sh 09:00 agy    # force Antigravity CLI
   ./scripts/install_cron.sh 09:00 opencode
   ```
5. Remove schedule: `./scripts/uninstall_cron.sh`.
6. Run a daily cycle manually now: `./scripts/daily_run.sh`.
   - Override CLI: `JOBAPPLY_AGENT_CLI=agy ./scripts/daily_run.sh`
   - Timeout: `JOBAPPLY_DAILY_TIMEOUT=7200 ./scripts/daily_run.sh`

## Antigravity native scheduling alternative

In Antigravity App/CLI you can also use the built-in `/schedule` command, e.g.:
`/schedule 09:00 Run /run-cycle`
Cron via `daily_run.sh` is more portable and logs to `data/logs/`.

## Requirements & caveats

- The machine must be powered on at the scheduled time; cron does not run missed jobs (use anacron/systemd timer for catch-up).
- Ensure `opencode` or `agy` is on PATH (the runner adds `~/.opencode/bin` and `~/.local/bin`).
- If `.creds.sh` is missing, the cycle logs a warning and email/outreach steps skip or dry-run.
- Never commit logs, `.creds.sh`, or any gitignored personal data.
