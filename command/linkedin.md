# Research LinkedIn hiring posts and send relevant outreach

## Command
```
agent: linkedin-researcher
```

## Behavior
1. Reads `data/profile.json` and `data/config.json` (`linkedin_research`, `linkedin_outreach`, `outreach_dry_run`, `daily_outreach_cap`)
2. Uses Playwright MCP to search recent LinkedIn hiring posts (read-only; stops on login wall/CAPTCHA)
3. Stores posts (deduped) in `data/linkedin_posts.json` via `scripts/linkedin_cli.py`
4. Filters posts for genuine fit with the profile; marks irrelevant/seniority-mismatch posts
5. For relevant posts with a real public contact email (in the post or on the company's official site), drafts a grounded short email + resume attachment and runs `scripts/outreach.py send`
   - If `outreach_dry_run: true` → `.eml` preview in `data/outreach/dry_run/` (no email sent)
   - If `outreach_dry_run: false` → real email, subject to `daily_outreach_cap` and dedupe
6. Marks posts with no public email as `manual_required`

## Guardrails
- Never messages/connects/comments/applies on LinkedIn
- Never guesses email addresses
- Never bypasses login walls or CAPTCHAs
- Never fabricates profile claims

## When to use
Run standalone with `/linkedin`, or as stage 8 of `/run-cycle` when `linkedin_research: true`.
