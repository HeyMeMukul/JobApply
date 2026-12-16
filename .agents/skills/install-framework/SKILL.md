---
name: install-framework
description: "Installs and bootstraps the JobApply multi-agent job-application framework on a new machine: clones the repo, runs bootstrap dependencies, builds the candidate profile from resume sources, prepares .creds.sh, verifies OpenCode/Antigravity configuration, and reports remaining manual steps. Use when a user shares the JobApply repo link and says 'install this framework', 'set this up', or 'install this repo'."
---

# Install JobApply

Follow `INSTALL.md` in the repository root end-to-end. Do not stop after cloning — complete every automatable step, then report exactly what the user must do manually.

## Quick decision tree

1. **Not inside the repo yet?**
   `git clone https://github.com/HeyMeMukul/JobApply.git && cd JobApply`
2. **In the repo?**
   - Run `./scripts/bootstrap.sh --auto-install` (creates dirs, copies `.creds.sh.example` → `.creds.sh` chmod 600, copies profile template if missing, installs missing CLI tools/Chromium/pypdf when possible, validates JSON/Python).
   - If system packages are missing and auto-install can't add them, tell the user the exact command and continue with what works.
3. **Profile**:
   - Look for resume/source files in `data/sources/` or ask the user for a resume path, LinkedIn data export, and portfolio URLs.
   - Build `data/profile.json` following `agent/subagents/profile-builder.md`. Never invent fields; ask when ambiguous.
   - If the user has no sources yet, leave the template in place and report that profile setup is pending.
4. **Email credentials**:
   - `.creds.sh` placeholder is created with `chmod 600`. Ask the user to edit `.creds.sh` directly with SMTP details (Gmail App Password recommended) — never ask them to paste secrets into chat.
   - Never print/log the contents. Run `python3 scripts/notify_email.py --status` and `python3 scripts/notify_email.py --test --dry-run`.
5. **Verify**:
   - `./scripts/bootstrap.sh --check`
   - `python3 -m py_compile scripts/*.py`
   - Confirm `data/config.json` still has `dry_run: true` and `outreach_dry_run: true`.
   - Confirm `.agents/mcp_config.json` and `opencode.json` exist.
6. **Daily automation**:
   - Offer `./scripts/install_cron.sh 09:00 [auto|opencode|agy]`.
   - Antigravity alternative: `/schedule 09:00 Run /run-cycle` (Agents with native scheduling).
7. **Report** what was installed, verification results, and the exact remaining manual steps (resume/profile, SMTP credentials, LinkedIn login, dry-run review).

## Guardrails

- Never fabricate profile data; never commit `.creds.sh` or any gitignored personal data.
- Do not send real emails, applications, or outreach during install; keep dry-run flags enabled.
- Do not bypass CAPTCHAs/login walls.
