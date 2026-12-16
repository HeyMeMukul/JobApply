# Daily automated run

## One-time schedule install
```bash
./scripts/install_cron.sh 09:00   # local time HH:MM
```
Installs a cron entry that runs `scripts/daily_run.sh` daily. The script:
1. Acquires `data/.daily_run.lock` (skips if a run is already active)
2. Runs `opencode run --agent job-orchestrator --auto --archived` headlessly with the full daily prompt (all configured stages: discover → scout → match → tailor → apply → track → LinkedIn research/outreach → email digest)
3. Appends output to `data/logs/daily_YYYY-MM-DD.log`

Remove the schedule with `./scripts/uninstall_cron.sh`.

## Run manually now
```bash
./scripts/daily_run.sh
```

## Before first daily run
- Review `data/config.json`: keep `dry_run: true` and `outreach_dry_run: true` initially
- Create `.creds.sh` from `.creds.sh.example` (`chmod 600`) and test with `python3 scripts/notify_email.py --test`
- Log in to LinkedIn once in the Playwright browser profile if using LinkedIn research
- Keep the machine awake at the scheduled time (cron requires the host to be running)
