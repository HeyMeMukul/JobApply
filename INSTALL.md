# Install JobApply

This repo is designed so **any AI coding agent** (Google Antigravity, OpenCode, Claude Code, Codex, Cursor, etc.) can install it end-to-end when the user shares the repo link and says **"install this framework"**.

## One-line prompt for any AI agent

Copy-paste this to the user's AI agent (along with the repo link):

> Clone `https://github.com/HeyMeMukul/JobApply` (or use the current checkout) and install this framework completely by following `INSTALL.md` end-to-end. Set up dependencies, build the profile from my resume/sources (ask me for paths or ambiguous details, never fabricate), prepare `.creds.sh` safely, verify everything, and report the remaining manual steps. Keep `dry_run` and `outreach_dry_run` enabled.

The repo root also contains `AGENTS.md` (always-on instructions for every agent) and Antigravity customizations in `.agents/` (rule, skills, custom agents, Playwright MCP config).

---

## For the installing AI agent — runbook

Follow these steps in order. Do as much as possible without stopping, and only ask the user for information you truly cannot infer.

### 1. Get the repo

```bash
git clone https://github.com/HeyMeMukul/JobApply.git
cd JobApply
```

If you are already inside a checkout, stay there and verify with `test -f scripts/bootstrap.sh`.

### 2. Bootstrap dependencies and runtime files

```bash
./install.sh                     # same as: ./scripts/bootstrap.sh --auto-install
```

This script:
- checks Python 3.10+, Node.js/`npx`, `opencode`, Antigravity CLI `agy`, Playwright Chromium, optional `pypdf`/LaTeX/Poppler;
- with `--auto-install`, installs missing CLI tools via their official installers and Playwright Chromium via `npx`;
- creates `data/logs/`, `data/outreach/drafts/`, `data/outreach/dry_run/`, `data/email_previews/`;
- copies `.creds.sh.example` → `.creds.sh` and sets `chmod 600` (placeholder only, never overwritten if it already exists);
- copies `data/profile.json.template` → `data/profile.json` only if missing;
- validates JSON files and Python syntax.

If something can't be auto-installed (for example system packages requiring `sudo`, or Node.js missing), show the user the exact command from the script output, continue with the rest, and report it at the end.

Optional full tailoring toolchain (only needed for PDF compilation/ATS checks):

```bash
# Debian/Ubuntu
sudo apt install texlive-luatex texlive-xetex texlive-latex-extra poppler-utils
```

### 3. Build the candidate profile

- Look for resume PDF/DOCX, LinkedIn data export, or portfolio/GitHub info in `data/sources/` and the repo root.
- If sources are missing, ask the user for their resume path or upload, LinkedIn export, portfolio/GitHub URLs.
- Follow `agent/subagents/profile-builder.md` exactly to write `data/profile.json`.
- **No fabrication:** every field must trace to a real source; ask before inferring ambiguous values. Leave unknown fields empty.
- Never overwrite an existing populated `data/profile.json` without asking.

### 4. Email credentials (`.creds.sh`)

- `.creds.sh` already exists as a placeholder with `chmod 600` and is gitignored.
- Ask the user to fill `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY`, `SMTP_USER`, `SMTP_PASS`, `EMAIL_FROM`, `EMAIL_TO` directly in `.creds.sh` (for Gmail: App Password from Google Account > Security > 2-Step Verification > App passwords).
- **Never ask the user to paste passwords into chat and never print/log the file contents.** If they insist, write the values into `.creds.sh` without echoing them and ensure `chmod 600`.
- Verify safely:
  ```bash
  python3 scripts/notify_email.py --status     # booleans/addresses only, never the password
  python3 scripts/notify_email.py --test --dry-run
  ```
- Do not send a real test email unless the user asks.

### 5. Verify installation

```bash
./scripts/bootstrap.sh --check
python3 -m py_compile scripts/*.py scripts/sources/*.py tools/*.py
python3 -m json.tool opencode.json >/dev/null
python3 -m json.tool .agents/mcp_config.json >/dev/null
```

Checklist:
- [ ] `data/config.json` exists and still has `"dry_run": true` and `"outreach_dry_run": true` (never silently disable dry-run).
- [ ] `.agents/rules/jobapply.md`, `.agents/skills/`, `.agents/agents/`, `.agents/mcp_config.json`, and `AGENTS.md` exist.
- [ ] `opencode.json`, `agent/`, `command/` exist.
- [ ] `.creds.sh` exists with mode `600` (placeholder acceptable until user fills it).
- [ ] `data/profile.json` is populated or marked pending with the exact missing sources.

### 6. Daily automation (offer it)

```bash
./scripts/install_cron.sh 09:00        # local time; auto-detects opencode or agy
./scripts/install_cron.sh 09:00 agy    # force Antigravity CLI
./scripts/install_cron.sh 09:00 opencode
```

If the user is in Antigravity and prefers native scheduling, they can use `/schedule 09:00 Run /run-cycle` instead. `scripts/daily_run.sh` logs to `data/logs/daily_YYYY-MM-DD.log` and locks against overlapping runs.

### 7. Final report to the user

Report:
- What was installed/verified (Python/Node/OpenCode/Antigravity CLI/Playwright/pypdf/LaTeX).
- Where the repo lives.
- What the user still must do manually:
  1. Fill `.creds.sh` (if placeholder) and optionally run `python3 scripts/notify_email.py --test`.
  2. Provide resume/sources if `data/profile.json` is still a template.
  3. Log in to LinkedIn once in the Playwright browser profile if using LinkedIn research.
  4. Review dry-run application screenshots and `data/email_previews/` / `data/outreach/dry_run/` before switching `dry_run: false` / `outreach_dry_run: false`.
- How to run: `/run-cycle`, `/discover`, `/linkedin`, `/email-digest`, `/daily` (Antigravity skills) or `./scripts/daily_run.sh`.

---

## How to run it

### Google Antigravity (App / IDE / CLI)

Open the repo folder in Antigravity (or run `agy` in the repo root). Antigravity automatically loads:
- `AGENTS.md` and `.agents/rules/jobapply.md` (rules)
- `.agents/skills/*/SKILL.md` (skills: `/install-framework`, `/run-cycle`, `/discover`, `/linkedin`, `/email-digest`, `/daily`)
- `.agents/agents/*.md` (custom agents matching the OpenCode subagents)
- `.agents/mcp_config.json` (Playwright MCP server; trust the workspace if prompted)

Just type `/run-cycle` or select the `job-orchestrator` agent. CLI example for one full cycle:

```bash
agy -p "Run /run-cycle following agent/orchestrator.md" --mode auto --dangerously-skip-permissions
```

### OpenCode

The repo includes `opencode.json` with the primary `job-orchestrator` agent, subagents, and Playwright MCP config. Run `opencode` in the repo root and use `/run-cycle`, `/discover`, `/linkedin`, `/email-digest`, `/daily`.

### Daily automation

```bash
./scripts/daily_run.sh            # run now; auto-detects opencode or agy
JOBAPPLY_AGENT_CLI=agy ./scripts/daily_run.sh
./scripts/install_cron.sh 09:00 agy
./scripts/uninstall_cron.sh
```

---

## Security rules for the installing AI

- Never print, echo, cat, copy to chat, or commit `.creds.sh` / `SMTP_PASS`.
- Never commit gitignored personal data (`data/profile.json`, `data/sources/`, `data/applications/`, `data/tracker.db`, `data/linkedin_posts.json`, `data/outreach/`, `data/logs/`, `data/postings.json`, `data/matches.json`, job-hunt reports, PDFs).
- Keep `dry_run: true` and `outreach_dry_run: true` during installation; do not submit applications or send outreach automatically.
- Never fabricate profile data, never bypass CAPTCHA/login walls, never auto-login.
- `linkedin-researcher` is read-only on LinkedIn; outreach only via email to explicitly published public contact addresses — never guessed addresses.

## Troubleshooting

- **`opencode` / `agy` not found**: run `./scripts/bootstrap.sh --auto-install` again or install manually:
  - OpenCode: `curl -fsSL https://opencode.ai/install | bash`
  - Antigravity CLI: `curl -fsSL https://antigravity.google/cli/install.sh | bash`
  - Make sure `~/.opencode/bin` and `~/.local/bin` are on `PATH`.
- **Playwright browser missing**: `npx -y playwright@latest install chromium`.
- **SMTP auth fails**: Gmail requires 2-Step Verification + a 16-character App Password (not the account password); check `SMTP_SECURITY` (`starttls` for 587, `ssl` for 465).
- **LaTeX missing**: tailoring still writes `.tex` + markdown mirrors with `pdf_status: pending_toolchain`; install `texlive-luatex texlive-xetex texlive-latex-extra poppler-utils` later.
- **LinkedIn login wall**: log in manually once in the Playwright browser profile, then rerun; the agent never bypasses login/CAPTCHA.
- **Cron didn't run**: cron requires the machine to be on at the scheduled time; check `data/logs/cron.log` and `data/logs/daily_YYYY-MM-DD.log`.
