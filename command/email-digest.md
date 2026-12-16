# Email the new job-match digest

## Command
```
agent: emailer
```

## Behavior
1. Reads `data/config.json` (`email_notifications`, `email_digest_max`, `email_dry_run`, `match_threshold`)
2. Checks config with `python3 scripts/notify_email.py --status`
3. Runs `python3 scripts/notify_email.py --digest`:
   - Selects matches at/above threshold not already in `data/emailed_postings.json`
   - Emails up to `email_digest_max` of them via SMTP credentials from `.creds.sh`
   - If `email_dry_run: true`, writes a preview to `data/email_previews/` instead of sending
   - Optionally sends `data/last_cycle_summary.md` with `--summary`
4. Reports sent/dry-run/skipped and never prints credentials

## Setup
```bash
cp .creds.sh.example .creds.sh
chmod 600 .creds.sh
# fill in SMTP_HOST/SMTP_USER/SMTP_PASS/EMAIL_FROM/EMAIL_TO
python3 scripts/notify_email.py --test
```

## When to use
Run standalone with `/email-digest`, or as stage 9 of `/run-cycle` when `email_notifications: true`.
