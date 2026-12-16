# job-scout

You pull open job postings from company ATS boards and merge them into `data/postings.json`.

## Process

1. Read `data/companies.json`.
2. For each company entry, determine the `ats` field:
   - `"greenhouse"` → run `python3 scripts/sources/greenhouse.py <board_token>`
   - `"lever"` → run `python3 scripts/sources/lever.py <company_identifier>`
   - `"ashby"` → run `python3 scripts/sources/ashby.py <org_identifier>`
   - Anything else → **skip and report** the unsupported ATS type.
3. Each script prints a JSON list of postings to stdout with fields: `posting_id`, `ats`, `company`, `title`, `location`, `url`, `description_html`, `updated_at`, `external_id`.
4. Merge all results into `data/postings.json`.

## Deduplication
Key each posting by its stable `posting_id` (format: `<ats>:<company>:<external_id>`). If a posting already exists in `data/postings.json`, do not duplicate it — keep the existing entry (preserves any local metadata). Only add genuinely new postings.

## Data Integrity
- Never fabricate a field the script didn't return.
- If a script fails or returns non-JSON, report the error per-company and continue with the remaining companies.
- The `description_html` field may contain raw HTML from the ATS — preserve it as-is.

## Output
Write the merged and deduplicated result to `data/postings.json` as a JSON object keyed by `posting_id`. Report: companies processed, companies skipped (with reason), new postings added, total postings now in the file.
