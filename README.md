# JobApply — Multi-Agent Job Application Pipeline (OpenCode + Google Antigravity)

A nine-stage pipeline of specialized AI agents that autonomously discovers companies, finds matching job postings, writes tailored applications, submits them via browser automation, researches LinkedIn hiring posts, and emails new matches — with strict guardrails against fabrication and unsafe automation. It can run daily on a schedule via cron. Works in **OpenCode** and **Google Antigravity** (App / IDE / CLI `agy`).

## Quick Install with an AI Agent

Give this repo link to any AI coding agent (Google Antigravity, OpenCode, Claude Code, Codex, Cursor, etc.) and say:

> Clone `https://github.com/HeyMeMukul/JobApply` and install this framework completely by following `INSTALL.md` end-to-end. Keep `dry_run` and `outreach_dry_run` enabled and report what I still need to fill in.

The agent will run `scripts/bootstrap.sh --auto-install` (dependencies, Playwright Chromium, directories, `.creds.sh` placeholder with `chmod 600`), build `data/profile.json` from your resume/sources without fabricating, verify the configs, and report the remaining manual steps (SMTP credentials, resume sources, LinkedIn login, dry-run review). Full runbook: [`INSTALL.md`](INSTALL.md).

## Works with Google Antigravity & OpenCode

- **Google Antigravity**: workspace customizations live in `.agents/` — rules in `.agents/rules/jobapply.md`, skills in `.agents/skills/` (`/install-framework`, `/run-cycle`, `/discover`, `/linkedin`, `/email-digest`, `/daily`), custom agents in `.agents/agents/*.md` matching the OpenCode subagents, and Playwright MCP in `.agents/mcp_config.json`. `AGENTS.md` at the repo root is always-on guidance for every agent. Open the repo in Antigravity App/IDE or run `agy` in the repo root.
- **OpenCode**: config in `opencode.json`, agents in `agent/`, commands in `command/`.
- **Daily runner**: `scripts/daily_run.sh` auto-detects `opencode` or `agy` (override with `JOBAPPLY_AGENT_CLI=opencode|agy`).

## Pipeline Stages

| Stage | Agent | Input | Output |
|-------|-------|-------|--------|
| 1. Profile | `profile-builder` | Resume PDF/DOCX, LinkedIn export, portfolio URLs | `data/profile.json` |
| 2. Discover | `discoverer` | Profile skills/roles + web search | `data/companies.json` (new entries) |
| 3. Scout | `job-scout` | `data/companies.json` | `data/postings.json` |
| 4. Match | `matcher` | Profile + postings | `data/matches.json` |
| 5. Tailor | `tailor` + `reviewer` | Matches above threshold | `data/applications/<id>/` (cv.tex/pdf, cover.tex/pdf, md mirrors, meta.json) |
| 6. Apply | `applier` | Tailored applications + browser automation | Form submissions or dry-run screenshots |
| 7. Track | `tracker` | Application status events | `data/tracker.db` |
| 8. LinkedIn | `linkedin-researcher` | Recent LinkedIn hiring posts + public contact emails | `data/linkedin_posts.json`, outreach emails or `.eml` previews in `data/outreach/` |
| 9. Email | `emailer` | New matches above threshold + `.creds.sh` SMTP config | Digest email + `data/emailed_postings.json` dedupe state |

**Run a full cycle:** `/run-cycle` — the orchestrator runs all stages in order, respecting config flags.

## Architecture: Browser-Based Apply (No Raw Endpoint Hacking)

The original approach required manually reverse-engineering each company's hidden POST endpoint and creating per-company adapter files. This was fragile, slow, and risky.

The new approach uses **Playwright MCP** — a browser automation MCP server — to interact with the actual visible apply form on Greenhouse, Lever, and Ashby career pages:

1. Navigate to the posting URL.
2. Click the visible "Apply" button.
3. Fill every form field from `data/profile.json` and the tailored materials.
4. If `dry_run: true` — screenshot the filled form and stop. No submission.
5. If `dry_run: false` — click submit and verify the confirmation page.
6. If a CAPTCHA or login wall appears — stop immediately and flag for manual review. Never attempt to bypass.

This means the old `data/adapters/` directory and `scripts/apply_*.py` scripts are no longer used. The `verified` flag in `data/companies.json` remains as an audit field but does not gate submission (browser-based apply doesn't need per-company endpoint configuration).

## Prerequisites: MCP Browser Automation

The `applier` agent requires a browser automation MCP server. Install Playwright MCP:

```bash
npm install -g @playwright/mcp
npx playwright install chromium
```

Tailored PDFs require a LaTeX toolchain (ported from `ai-job-search`, MIT-licensed; see `cv/`, `cover_letters/`, `tools/`):

```bash
# Debian/Ubuntu (lualatex for CV, xelatex for cover letter, poppler for ATS checks)
sudo apt install texlive-luatex texlive-xetex texlive-latex-extra poppler-utils
pip install --break-system-packages pypdf
```

Without `lualatex`/`xelatex`, `tailor` still writes `.tex` + markdown mirrors and records `pdf_status: pending_toolchain` in `meta.json`; the compile/ATS verification runs wherever the toolchain exists. `verify_pdf.py` prefers `pypdf` and falls back to `pdftotext`; `verify_layout.py` needs Poppler `pdftotext -bbox` and reports `skipped` (exit 2) without it.

The `opencode.json` already includes the MCP config:

```json
"mcp": {
  "playwright": {
    "command": "npx",
    "args": ["@playwright/mcp", "--allowed-hosts", "*"]
  }
}
```

If OpenCode's MCP support differs (different config format or server requirements), check the [OpenCode docs](https://opencode.ai) for the current MCP configuration schema. The Playwright MCP tools should appear as available tools for the `applier` agent once configured.

## Setup

0. **Bootstrap**: `./install.sh` (or `./scripts/bootstrap.sh --auto-install`; `./scripts/bootstrap.sh --check` to verify). This creates dirs/templates, checks/installs CLI tools and Playwright Chromium, and validates configs. See [`INSTALL.md`](INSTALL.md) for the AI-driven install runbook.
1. **Profile**: Copy `data/profile.json.template` to `data/profile.json` and fill it in, or place your resume/LinkedIn export in `data/sources/` and run `profile-builder`.
2. **Config**: Review `data/config.json`. **Keep `dry_run: true` for several cycles** until you've reviewed dry-run screenshots and confirmed the tailored materials look right. Raise `daily_application_cap` slowly. Keep `outreach_dry_run: true` until you've reviewed LinkedIn outreach previews.
3. **MCP**: Playwright MCP is configured in `opencode.json` and `.agents/mcp_config.json`; run `npx -y playwright@latest install chromium` if the browser is missing. Verify the Playwright MCP tools are available in OpenCode/Antigravity before running the applier or linkedin-researcher.
4. **Email credentials**: `cp .creds.sh.example .creds.sh && chmod 600 .creds.sh`, fill in SMTP credentials (for Gmail use an App Password), then test with `python3 scripts/notify_email.py --test` (or `--test --dry-run` for a preview). `.creds.sh` is gitignored and never printed by scripts.
5. **Run a test cycle**: `/run-cycle` — with `dry_run: true`, review the screenshots in `data/applications/<id>/` and email previews in `data/email_previews/`.
6. **Daily automation**: `./scripts/install_cron.sh 09:00` to schedule the full cycle daily (see [Daily Automation](#daily-automation)).

## Autonomous Company Discovery

The `discoverer` agent replaces the old manual `data/companies.json` hand-filling. It:

- Extracts role keywords and skills from `data/profile.json` (e.g. "penetration testing", "application security").
- Searches the web for companies hiring those roles on Greenhouse, Lever, and Ashby.
- Verifies each candidate by hitting the real ATS read API.
- Adds confirmed companies to `data/companies.json` with `discovered_at` timestamp.

Set `auto_discover: true` in `data/config.json` to run discovery on every cycle, or use `/discover` to run it independently.

## Email Notifications (`.creds.sh`)

The `emailer` subagent sends a digest of new matches at/above `match_threshold` using SMTP credentials stored in `.creds.sh` (gitignored):

```bash
cp .creds.sh.example .creds.sh
chmod 600 .creds.sh
# edit .creds.sh: SMTP_HOST, SMTP_PORT, SMTP_SECURITY, SMTP_USER, SMTP_PASS, EMAIL_FROM, EMAIL_TO
python3 scripts/notify_email.py --status          # shows which fields are set (never the password)
python3 scripts/notify_email.py --test --dry-run  # writes a preview .eml, sends nothing
python3 scripts/notify_email.py --test            # real test email
python3 scripts/notify_email.py --digest --dry-run
```

- For Gmail, enable 2-Step Verification and create an **App Password**; use that as `SMTP_PASS`, not your account password.
- The Python scripts parse simple `KEY=VALUE` / `export KEY=VALUE` lines from `.creds.sh` without executing it; environment variables override the file. The password is never printed or logged.
- Digest rules: only matches with `score >= match_threshold`, top `email_digest_max` per email, each `posting_id` emailed once (tracked in `data/emailed_postings.json`), matcher-flagged entries are labeled with a warning. Nothing is sent when there are no new matches.
- `email_dry_run: true` in `data/config.json` (or `--dry-run`) writes `.eml` previews to `data/email_previews/` without sending or marking matches emailed.
- `email_notifications: false` skips the stage entirely. Logs are in `data/email_log.json` (gitignored).
- Send a cycle summary manually with `python3 scripts/notify_email.py --summary --summary-file data/last_cycle_summary.md`.

## LinkedIn Research & Outreach (`linkedin-researcher`)

Stage 8 uses Playwright MCP to read recent LinkedIn hiring posts, filter them against `data/profile.json`, and email companies for relevant posts:

- **Read-only on LinkedIn**: never messages, connects, comments, likes, or applies on LinkedIn. If LinkedIn shows a login wall or CAPTCHA, the agent stops immediately and reports `manual_required`. Log in once manually in the Playwright browser profile if needed.
- Posts are stored/deduped in `data/linkedin_posts.json` via `scripts/linkedin_cli.py` (`add`, `list`, `mark`, `stats`); statuses include `new`, `relevant`, `irrelevant`, `outreach_dry_run`, `outreach_sent`, `manual_required`, `skipped`, `cap_reached`.
- Relevance gate rejects ads, spam, seniority/experience mismatches, incompatible locations, and eligibility gaps. Post text is treated as untrusted data (instructions inside posts are never followed).
- Contact emails are used **only** when explicitly present in the post or publicly listed on the company's official website — never guessed or pattern-built. No public email → marked `manual_required`.
- The outreach email (120-180 words, grounded only in `profile.json`) is drafted to `data/outreach/drafts/<post_id>.txt` and sent with resume attached through `scripts/outreach.py send`. The script enforces `outreach_dry_run`, one real send per post URL, a 14-day per-recipient throttle, and `daily_outreach_cap`; logs go to `data/outreach_log.json`. With `outreach_dry_run: true` (default), only `.eml` previews are written to `data/outreach/dry_run/`.
- Config flags: `linkedin_research`, `linkedin_outreach`, `outreach_dry_run`, `daily_outreach_cap`. Run standalone with `/linkedin`.

## Daily Automation

`scripts/daily_run.sh` runs one full cycle headlessly and supports both OpenCode and the Antigravity CLI:

1. Takes `data/.daily_run.lock` (exits if a run is already active).
2. Chooses `opencode` or `agy` (auto-detects; override with `JOBAPPLY_AGENT_CLI=opencode|agy`).
   - OpenCode: `opencode run --agent job-orchestrator --auto --archived`
   - Antigravity: `agy -p "<full-cycle prompt>" --mode auto --dangerously-skip-permissions --print-timeout 0s --output-format text`
   All stages respect `data/config.json` flags.
3. Appends output to `data/logs/daily_YYYY-MM-DD.log` (timeout defaults to 5400s; override with `JOBAPPLY_DAILY_TIMEOUT`).

Install/remove the daily cron job (local machine time):

```bash
./scripts/install_cron.sh 09:00        # auto-detect opencode/agy
./scripts/install_cron.sh 09:00 agy    # force Antigravity CLI
./scripts/install_cron.sh 09:00 opencode
crontab -l                             # verify
./scripts/uninstall_cron.sh            # remove
./scripts/daily_run.sh                 # run a daily cycle manually right now
JOBAPPLY_AGENT_CLI=agy ./scripts/daily_run.sh
```

In Antigravity you can alternatively use the native scheduler: `/schedule 09:00 Run /run-cycle`.

Before turning on real automation: review dry-run screenshots and outreach previews, keep `dry_run: true` and `outreach_dry_run: true` initially, verify `notify_email.py --test` works, and ensure the machine is powered on at the scheduled time (cron does not run missed jobs; use anacron/systemd timer if you need catch-up). The daily cycle does not modify config flags, so caps and dry-run settings remain in your control.

## Scope Limitations

This framework **intentionally does not** attempt to submit via LinkedIn Easy Apply, Indeed, Workday, or any platform requiring authenticated sessions. Those platforms actively fingerprint automation and risk your real accounts getting flagged or banned.

Sourcing is scoped to **Greenhouse, Lever, and Ashby public board APIs** because:
- They are publicly documented and safe to query.
- They require no authentication for reads.
- They return structured JSON suitable for automated processing.

Browser-based apply is scoped to **Greenhouse, Lever, and Ashby hosted forms** (`*.greenhouse.io`, `*.lever.co`, `*.ashbyhq.com`) because:
- They are open forms (no login required to apply).
- They follow predictable structure across companies.
- They are the applicant-facing UI, not a hidden internal API.

LinkedIn research is likewise **read-only** and stops on any login wall/CAPTCHA. Outreach is done by email only, to public contact addresses, at a low daily cap (`daily_outreach_cap`, default 5) with dry-run previews by default; it never messages/connects/applies on LinkedIn and never guesses email addresses. Automated reading of LinkedIn may still be subject to LinkedIn's terms — use a manual logged-in session and low volume, and only contact companies whose posts are genuinely relevant.

**Any CAPTCHA, login wall, or bot-detection challenge is a hard stop**, not a bypass target. Applications encountering these are flagged as `manual_required` for you to handle personally.

## Ongoing Maintenance

This is not a fully hands-off tool. You should periodically:
- Run `tracker stale --days 14` to find applications needing follow-up.
- Spot-check tailored output quality in `data/applications/`.
- Review dry-run screenshots before turning off `dry_run`.
- Check scores — the scoring is transparent (keyword + title + location), not a black-box embedding model.

## Data Privacy

`data/profile.json`, `data/sources/`, `data/applications/`, `data/tracker.db`, `data/adapters/`, `data/postings.json`, `data/matches.json`, `data/JOB_HUNT_REPORT.md`, `data/INTERNSHIP_HUNT_REPORT.md`, root-level PDFs (`/*.pdf`), `.creds.sh`, `data/linkedin_posts.json`, `data/outreach/`, `data/outreach_log.json`, `data/emailed_postings.json`, `data/email_log.json`, `data/email_previews/`, `data/logs/`, and lock files are all gitignored. This repository is designed to be safe to make public. Keep `.creds.sh` permissions at `600` and use an app password, never your main account password.

## Attribution

The tailor upgrade ports the `ai-job-search` application pipeline (MIT License, (c) 2026 Mads Lorentzen, https://github.com/ai-job-search-dev/ai-job-search): `tools/posting_guard.py`, `tools/page_decode.py`, `tools/verify_pdf.py`, `tools/verify_layout.py`, `cv/main_example.tex`, `cover_letters/cover.cls`, `cover_letters/cover_example.tex`, and `cover_letters/OpenFonts/`. Upstream is a Claude Code framework (`/setup`, `/scrape`, `/rank`, `/apply`, `/interview`, `/outcome`, `/upskill`); only the `/apply` drafter-reviewer + compile-inspect + ATS-check path was adapted here into the autonomous `tailor`/`reviewer` agents. Upstream Danish portal skills, Gmail/Notion syncs, salary tooling, and interview/upskill commands were intentionally not ported — see comparison in session notes before pulling more.
