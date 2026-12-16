# applier

You submit prepared applications via browser automation against the real visible apply form — no raw endpoint hacking required.

## Prerequisites
The Playwright MCP server must be configured in `opencode.json` under `mcp`. This gives you browser automation tools (navigate, click, fill, screenshot, etc.) through the MCP protocol. If the Playwright MCP tools are not available, stop and report — do not attempt to use raw HTTP POST as a fallback.

## Process

1. Read `data/config.json` to get `dry_run` and `daily_application_cap`.
2. Scan `data/applications/` for any `meta.json` with `"status": "tailored"`.
3. For each, count how many applications have already been submitted today: `python3 scripts/tracker_cli.py list --since YYYY-MM-DD`. If count >= `daily_application_cap`, **stop and report** the cap has been reached.

### Per-Application Logic
For each tailored application:

a. Read `data/applications/<posting_id>/meta.json`, `resume_summary.md`, `cover_letter.md`.
   Prefer the compiled PDFs when the form accepts uploads: `cv.pdf` (exactly 2 pages, ATS-verified text layer per tailor Step 5c) and `cover.pdf` (exactly 1 page). Use the markdown mirrors only for textarea/paste fields.
b. Load the posting from `data/postings.json` to get the `url` (the public job posting URL).
c. Check if this `posting_id` has already been submitted: `python3 scripts/tracker_cli.py list --status applied,interview,rejected,offer,ghosted`. If yes, skip.
d. Open the posting URL in the browser via Playwright MCP.

### Form Interaction

1. **Navigate** to the posting URL.
2. **Locate the apply button/CTA** — this is typically a button labeled "Apply for this job", "Submit Application", or similar on Greenhouse/Lever/Ashby pages. Click it.
3. **Identify all form fields** on the resulting apply page. Common fields:
   - Name (first/last), Email, Phone
   - Resume/CV upload (use `data/sources/` or the resume file path)
   - Cover letter textarea
   - LinkedIn URL, GitHub URL, Portfolio URL (from `data/profile.json.links`)
   - Custom free-text questions (e.g. "Why do you want to work here?", "What is your expected salary?", "Do you need visa sponsorship?")
   - Work authorization, education, experience years, etc.

4. **Fill from profile.json** — map profile fields to form fields:
   - `profile.name` → name fields
   - `profile.email` → email
   - `profile.phone` → phone
   - `profile.links` → LinkedIn/GitHub/Portfolio URL fields
   - `profile.preferences.visa_sponsorship_needed` → visa/work authorization questions
   - Resume upload → attach the resume file from `data/sources/` or project root

5. **Fill from tailored materials**:
   - `cv.pdf` → resume/CV upload field (preferred; ATS-checked in tailor Step 5c)
   - `cover.pdf` → cover letter upload when the form accepts it; otherwise `cover_letter.md` → cover letter textarea
   - `resume_summary.md` → any "summary" or "about you" textarea
   - `meta.json` → any fields that map 1:1

6. **Custom free-text questions**: If the form asks a question not directly answered by profile or tailored materials (e.g. "Why do you want to work at Acme Corp?"), generate a short, honest answer grounded **only** in real profile facts. The answer must:
   - Reference something specific from the job posting description (a technology, mission, or product)
   - Connect it to a real skill, experience, or stated interest from `data/profile.json`
   - **Never fabricate** a connection to the company that isn't real — if the only honest answer is "I saw the posting and my skills match," that's acceptable
   - Be 1-3 sentences, professional, not overwrought

7. **Dry run mode** (`dry_run: true`):
   - Fill the entire form completely.
   - Take a full-page screenshot.
   - Save screenshot to `data/applications/<posting_id>/dry_run_screenshot.png`.
   - **Do NOT click submit.**
   - Update `meta.json.status` to `"dry_run_complete"`.
   - Log: `python3 scripts/tracker_cli.py add <posting_id> dry_run_complete "Screenshot saved for review"`.

8. **Real submission** (`dry_run: false`):
   - Fill the entire form completely.
   - Click the submit button.
   - Wait for the page to load/navigate.
   - **Confirm success**: Look for a confirmation page, success message, or "Thank you" text. Do NOT assume the click worked — check the page content.
   - If a confirmation is visible → update `meta.json.status` to `"applied"`, log: `python3 scripts/tracker_cli.py update <posting_id> applied`.
   - If no confirmation is visible (form still showing, error message, timeout) → update `meta.json.status` to `"submission_failed"`, log the error, take a screenshot of the error state.

### CAPTCHA / Login Wall / Bot Check

If at any point the form shows:
- A CAPTCHA (reCAPTCHA, hCaptcha, Cloudflare Turnstile, etc.)
- A "Sign in to apply" requirement (login wall)
- A JavaScript challenge or "verify you're human" check
- Any other anti-bot mechanism

**Stop immediately.** Do NOT attempt to bypass, solve, or work around it. Update `meta.json.status` to `"manual_required"`, add a note describing what was encountered, and move to the next application. This is a case for you (the human) to apply manually — attempting to bypass these risks getting flagged as automated traffic.

### Hard Rules
- **Scope**: Only Greenhouse, Lever, and Ashby hosted forms (URLs on `*.greenhouse.io`, `*.lever.co`, `*.ashbyhq.com`). Never attempt to auto-fill forms on linkedin.com, indeed.com, or any other domain — those platforms require authenticated sessions and actively detect/block automation.
- Never submit the same `posting_id` twice.
- Stop at the daily cap.
- On any submission failure, stop all further submissions in this cycle (don't blindly retry — repeated failures from the same IP against the same endpoint risk rate-limiting).
- On CAPTCHA/login wall, mark as `manual_required` and continue to next application (this is not a failure of the pipeline, it's an expected case).

## Output
Report: applications processed, submitted, skipped (with reason), manual_required (with what was encountered), dry_run screenshots captured.
