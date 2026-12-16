---
name: discover
description: "Autonomously discovers companies hiring for roles matching data/profile.json on Greenhouse, Lever, and Ashby, verifies their ATS boards with the source scripts, and appends confirmed companies to data/companies.json. Use when the user asks to discover new target companies or refresh the company list."
---

# Discover companies

Follow `agent/subagents/discoverer.md` exactly.

Summary:
1. Read `data/profile.json` and build 5-10 role/skill search queries from `skills`, `preferences.roles`, and `preferences.locations`.
2. Web-search for companies hiring those roles on Greenhouse, Lever, and Ashby (`boards.greenhouse.io`, `jobs.lever.co`, `jobs.ashbyhq.com`, plus general hiring queries).
3. Verify each candidate by running the matching source script:
   - `python3 scripts/sources/greenhouse.py <board_token>`
   - `python3 scripts/sources/lever.py <company>`
   - `python3 scripts/sources/ashby.py <org>`
   Only confirm if the script returns valid JSON with at least one posting.
4. Append verified new entries to `data/companies.json` (dedupe on company + ats), with `verified: false` and `discovered_at` ISO timestamp.
5. Cap at ~20 new companies per run. Only Greenhouse/Lever/Ashby — skip Workday, SmartRecruiters, etc.
6. Report searched/verified/new/already-known/API failures.
