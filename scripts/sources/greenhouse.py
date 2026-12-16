#!/usr/bin/env python3
"""Fetch open postings from a Greenhouse job board.

Usage: python3 greenhouse.py <board_token>

Fetches from: https://boards-api.greenhouse.io/v1/boards/<board_token>/jobs?content=true
Reference: https://developers.greenhouse.io/job-board.html
"""

import json
import sys
import urllib.request


def fetch_jobs(board_token: str) -> list[dict]:
    url = f"https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true"
    req = urllib.request.Request(url, headers={"User-Agent": "JobApply/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"ERROR: Failed to fetch or parse Greenhouse API for board '{board_token}': {e}", file=sys.stderr)
        sys.exit(1)

    jobs = data.get("jobs", [])
    postings = []
    for job in jobs:
        try:
            external_id = str(job["id"])
            posting_id = f"greenhouse:{board_token}:{external_id}"
            postings.append({
                "posting_id": posting_id,
                "ats": "greenhouse",
                "company": board_token,
                "title": job.get("title", ""),
                "location": job.get("location", {}).get("name", ""),
                "url": job.get("absolute_url", ""),
                "description_html": job.get("content", ""),
                "updated_at": job.get("updated_at", ""),
                "external_id": external_id,
            })
        except (KeyError, TypeError) as e:
            print(f"WARNING: Skipping a job entry due to missing field: {e}", file=sys.stderr)
            continue

    return postings


def main() -> None:
    if len(sys.argv) != 2:
        print("Usage: python3 greenhouse.py <board_token>", file=sys.stderr)
        sys.exit(1)

    board_token = sys.argv[1]
    postings = fetch_jobs(board_token)
    print(json.dumps(postings, indent=2))


if __name__ == "__main__":
    main()
