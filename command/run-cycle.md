# Run a full autonomous job application cycle

## Command
```
agent: job-orchestrator
```

## Behavior
Runs one full pipeline pass:
1. **profile-builder** — only if `data/profile.json` is missing or stale
2. **discoverer** — if `config.auto_discover` is true, finds companies hiring for matching roles and adds to `data/companies.json`
3. **job-scout** — pull new postings from all companies in `data/companies.json`
4. **matcher** — score and sanity-check all postings against the profile
5. **tailor** — write resume summaries and cover letters for matches above `match_threshold`
6. **applier** — fill forms via browser automation; screenshots only if `dry_run: true`; real submits if `dry_run: false`
7. **tracker** — show current application status
8. **linkedin-researcher** — if `config.linkedin_research` is true, scan recent LinkedIn hiring posts (read-only), filter against profile, and send/dry-run grounded outreach emails with resume attached for relevant posts with a public contact email
9. **emailer** — if `config.email_notifications` is true, email the new-match digest (+ cycle summary) via SMTP using `.creds.sh`

## Summary
After completion, the orchestrator writes the summary to `data/last_cycle_summary.md` and reports:
- Companies newly discovered (if discovery ran)
- Postings found (new + total)
- Matches above threshold (count)
- Applications tailored (count)
- Applications submitted or dry-run screenshots captured (count)
- Postings marked `manual_required` (CAPTCHA/login wall — need personal attention)
- LinkedIn posts scanned/stored, relevant count, outreach drafted/sent, LinkedIn manual_required items
- Email digest status and matches included
- Anything skipped, with the specific reason

## Daily automation
Run `./scripts/install_cron.sh HH:MM` once to schedule this cycle daily via `scripts/daily_run.sh` (see README). To run a scheduled cycle manually:
```bash
./scripts/daily_run.sh
```
