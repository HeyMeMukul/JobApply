#!/usr/bin/env python3
"""Fetch open postings from a Lever job board.

Usage: python3 lever.py <company>

Fetches from: https://api.lever.co/v0/postings/<company>?mode=json
Reference: https://github.com/lever/postings-api
"""

import json
import sys
import urllib.request


def fetch_jobs(company: str) -> list[dict]:
    url = f"https://api.lever.co/v0/postings/{company}?mode=json"
    req = urllib.request.Request(url, headers={"User-Agent": "JobApply/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"ERROR: Failed to fetch or parse Lever API for company '{company}': {e}", file=sys.stderr)
        sys.exit(1)

    postings_data = []
    # Lever returns either a list or a dict with 'postings' key in some versions
    if isinstance(data, list):
        postings_data = data
    elif isinstance(data, dict):
        postings_data = data.get("postings", data.get("data", []))
        if not postings_data and isinstance(data.get("results"), list):
            postings_data = data["results"]

    postings = []
    for job in postings_data:
        try:
            external_id = str(job["id"])
            posting_id = f"lever:{company}:{external_id}"
            postings.append({
                "posting_id": posting_id,
                "ats": "lever",
                "company": company,
                "title": job.get("text", job.get("title", "")),
                "location": _format_lever_location(job.get("categories", {})),
                "url": job.get("hostedUrl", job.get("applyUrl", "")),
                "description_html": _get_lever_description(job),
                "updated_at": job.get("updatedAt", ""),
                "external_id": external_id,
            })
        except (KeyError, TypeError) as e:
            print(f"WARNING: Skipping a job entry due to missing field: {e}", file=sys.stderr)
            continue

    return postings


def _format_lever_location(categories: dict) -> str:
    location = categories.get("location", categories.get("allLocations", ""))
    if isinstance(location, list):
        return ", ".join(location)
    if isinstance(location, str):
        return location
    return ""


def _get_lever_description(job: dict) -> str:
    desc = job.get("descriptionPlain", job.get("description", ""))
    if not desc:
        lists = job.get("lists", [])
        for lst in lists:
            desc += lst.get("text", "") + "\n" + "\n".join(lst.get("content", []))
    return desc


def main() -> None:
    if len(sys.argv) != 2:
        print("Usage: python3 lever.py <company>", file=sys.stderr)
        sys.exit(1)

    company = sys.argv[1]
    postings = fetch_jobs(company)
    print(json.dumps(postings, indent=2))


if __name__ == "__main__":
    main()
