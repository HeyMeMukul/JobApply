---
name: email-digest
description: "Sends the JobApply new-job-match email digest (and optional cycle summary) over SMTP using credentials from .creds.sh via scripts/notify_email.py, with posting_id dedupe and dry-run previews. Use when the user asks to email job matches, send the digest, test SMTP, or email a cycle summary."
---

# Email job-match digest

Follow `agent/subagents/emailer.md` exactly.

1. Read `data/config.json`; if `email_notifications` is false, report skipped.
2. Run `python3 scripts/notify_email.py --status` to verify config (never prints the password). If `.creds.sh` is missing and `email_dry_run` is false, report setup steps and stop.
3. Send digest: `python3 scripts/notify_email.py --digest`
   - Selects matches with `score >= match_threshold` excluding `data/emailed_postings.json` dedupe state, capped at `email_digest_max`.
   - If `email_dry_run: true` (or `--dry-run`), writes a `.eml` preview to `data/email_previews/` and does not mark matches emailed.
   - Sends nothing when there are no new matches.
4. Optional summary: `python3 scripts/notify_email.py --summary --summary-file data/last_cycle_summary.md`
5. Test: `python3 scripts/notify_email.py --test` (`--dry-run` for preview only).

## Hard rules

- Never print, echo, cat, or log `.creds.sh` or `SMTP_PASS`.
- Only send to configured `EMAIL_TO` unless the user explicitly passes `--to`.
- Never hand-edit `data/emailed_postings.json` or `data/email_log.json`.
- Do not retry failed SMTP sends in a loop; report the error clearly.

Report digest status (sent / dry-run preview / skipped), number included/remaining pending, summary status, and any SMTP/config errors.
