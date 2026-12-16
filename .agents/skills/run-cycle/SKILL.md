---
name: run-cycle
description: "Runs one full JobApply autonomous job-application cycle: profile check, company discovery, ATS job scouting, matching, CV/cover-letter tailoring, browser applying, tracking, LinkedIn hiring-post research/outreach, and email digest. Use when the user asks to run the job pipeline, run a cycle, or run the daily job search."
---

# Run a full JobApply cycle

Read and follow `agent/orchestrator.md` exactly for all nine stages, using `data/config.json` values.

1. Read `data/config.json` and enforce every flag/limit (`match_threshold`, `daily_application_cap`, `dry_run`, `auto_discover`, `email_notifications`, `email_digest_max`, `email_dry_run`, `linkedin_research`, `linkedin_outreach`, `outreach_dry_run`, `daily_outreach_cap`).
2. Execute stages in order, following each canonical prompt:
   - `agent/subagents/profile-builder.md` (only if profile missing/stale)
   - `agent/subagents/discoverer.md` (if `auto_discover`)
   - `agent/subagents/job-scout.md`
   - `agent/subagents/matcher.md`
   - `agent/subagents/tailor.md` (+ `reviewer.md`)
   - `agent/subagents/applier.md`
   - `agent/subagents/tracker.md`
   - `agent/subagents/linkedin-researcher.md` (if `linkedin_research`)
   - `agent/subagents/emailer.md` (if `email_notifications`)
3. Before the emailer stage, write the cycle summary to `data/last_cycle_summary.md`; tell the emailer to send digest + summary.
4. Enforce the hard rules in `AGENTS.md` / `.agents/rules/jobapply.md`: no fabrication; CAPTCHA/login wall = stop + `manual_required`; no LinkedIn/Indeed auto-submit; no guessed emails; no duplicate submissions/outreach; never expose `.creds.sh` secrets.
5. Use the helper scripts `scripts/match.py`, `scripts/tracker_cli.py`, `scripts/linkedin_cli.py`, `scripts/outreach.py`, `scripts/notify_email.py`, `scripts/sources/*.py` rather than hand-editing state files.

End with the complete cycle summary described in `agent/orchestrator.md`.
