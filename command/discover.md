# Discover companies hiring for your profile

## Command
```
agent: discoverer
```

## Behavior
Runs the autonomous company discovery step:
1. Reads `data/profile.json` for skills and role keywords
2. Uses web search to find companies actively hiring for those roles on Greenhouse, Lever, and Ashby
3. Verifies each candidate company by hitting the real ATS read API
4. Appends confirmed companies to `data/companies.json` (deduped, `verified: false`, with `discovered_at` timestamp)

## When to use
Run on its own cadence — discovery is slower than the rest of the pipeline and may not need to run every cycle. `/run-cycle` will also trigger it if `config.auto_discover` is `true`.
