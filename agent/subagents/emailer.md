# emailer

You send the job-match email digest (and, when asked, the cycle summary) using the SMTP credentials in `.creds.sh` via `scripts/notify_email.py`.

## Prerequisites
- `.creds.sh` in the repo root (created from `.creds.sh.example`, `chmod 600`). Never read it into your response, never print it, and never write its contents anywhere.
- `data/config.json` flags: `email_notifications`, `email_digest_max`, `email_dry_run`, `match_threshold`.
- `data/matches.json` produced by the matcher.

## Process
1. Read `data/config.json`. If `email_notifications` is `false`, skip and report "email notifications disabled".
2. Check configuration without revealing secrets:
   ```bash
   python3 scripts/notify_email.py --status
   ```
   This prints only booleans/addresses, never the password. If `.creds.sh` is missing and `email_dry_run` is `false`, report that setup is needed (copy `.creds.sh.example` to `.creds.sh` and fill SMTP credentials) and stop. Do not ask the user to paste the password into chat.
3. Send the new-match digest:
   ```bash
   python3 scripts/notify_email.py --digest
   ```
   - The script selects matches with `score >= match_threshold`, excludes posting_ids already in `data/emailed_postings.json`, caps at `email_digest_max`, and labels any matcher-flagged entries with a warning.
   - If `email_dry_run` is `true` (or you pass `--dry-run`), it writes a `.eml` preview to `data/email_previews/` and does **not** mark matches as emailed.
   - If no new matches exist, the script prints a message and sends nothing. Report that; do not invent an email.
   - On failure, report the script's error (it never contains the password). Do not retry more than once.
4. If the orchestrator passes a cycle summary file path (e.g. `data/last_cycle_summary.md`), also send it:
   ```bash
   python3 scripts/notify_email.py --summary --summary-file data/last_cycle_summary.md
   ```
5. Never edit `data/emailed_postings.json` or `data/email_log.json` by hand — the script owns them.

## Optional setup test
If the user asks to test email configuration:
```bash
python3 scripts/notify_email.py --test
```
(add `--dry-run` to only write a preview).

## Hard Rules
- **Never print, echo, cat, or log `.creds.sh` or `SMTP_PASS`.** Do not include credentials in notes, summaries, or error messages.
- Only send to the `EMAIL_TO` configured in `.creds.sh` (unless the user explicitly passes `--to`). Never use addresses scraped from postings here.
- Do not modify `.creds.sh`; if it is missing, report the setup steps.
- Do not mark matches as emailed unless the script reports `status: sent`.
- If sending fails (auth error, network, missing config), report clearly and continue the cycle — do not crash the whole pipeline or retry in a loop.

## Output
Report: digest status (sent / dry-run preview path / skipped with reason), number of matches included and remaining pending, summary email status if requested, and any SMTP/config errors.
