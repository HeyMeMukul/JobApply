#!/usr/bin/env python3
"""Fetch open postings from an Ashby job board.

Usage: python3 ashby.py <org>

Fetches from: https://api.ashbyhq.com/posting-api/job-board/<org>?includeCompensation=true
Reference: https://developers.ashbyhq.com/reference/jobpostingsync

NOTE: The response shape has varied across accounts/API versions.
If this script errors, spot-check against the current Ashby docs.
"""

import json
import sys
import urllib.request


def fetch_jobs(org: str) -> list[dict]:
    url = f"https://api.ashbyhq.com/posting-api/job-board/{org}?includeCompensation=true"
    req = urllib.request.Request(url, headers={"User-Agent": "JobApply/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"ERROR: Failed to fetch or parse Ashby API for org '{org}': {e}", file=sys.stderr)
        sys.exit(1)

    jobs = data.get("jobs", data.get("postings", data.get("data", [])))
    if isinstance(jobs, dict):
        jobs = jobs.get("jobs", jobs.get("postings", jobs.get("data", [])))

    postings = []
    for job in jobs:
        try:
            external_id = str(job["id"])
            posting_id = f"ashby:{org}:{external_id}"
            title = job.get("title", "")
            location = job.get("location", "")
            if isinstance(location, dict):
                location = location.get("name", location.get("address", str(location)))
            postings.append({
                "posting_id": posting_id,
                "ats": "ashby",
                "company": org,
                "title": title,
                "location": location if isinstance(location, str) else str(location),
                "url": job.get("applyUrl", job.get("jobUrl", "")),
                "description_html": job.get("descriptionHtml", job.get("description", "")),
                "updated_at": job.get("updatedAt", job.get("publishedAt", "")),
                "external_id": external_id,
            })
        except (KeyError, TypeError) as e:
            print(f"WARNING: Skipping a job entry due to missing field: {e}", file=sys.stderr)
            continue

    return postings


def main() -> None:
    if len(sys.argv) != 2:
        print("Usage: python3 ashby.py <org>", file=sys.stderr)
        sys.exit(1)

    org = sys.argv[1]
    postings = fetch_jobs(org)
    print(json.dumps(postings, indent=2))


if __name__ == "__main__":
    main()
