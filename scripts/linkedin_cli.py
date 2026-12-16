#!/usr/bin/env python3
"""Store and manage LinkedIn hiring posts discovered by linkedin-researcher.

Usage:
  python3 scripts/linkedin_cli.py add --json-file FILE     # single object or list; '-' / omitted = stdin
  python3 scripts/linkedin_cli.py list [--status a,b] [--limit N] [--json]
  python3 scripts/linkedin_cli.py mark <post_id> <status> [--note TEXT] [--email EMAIL] [--company NAME]
  python3 scripts/linkedin_cli.py stats

State file: data/linkedin_posts.json (gitignored)

Statuses: new, irrelevant, relevant, outreach_dry_run, outreach_sent,
          manual_required, skipped, cap_reached
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("JOBAPPLY_DATA_DIR", str(ROOT / "data")))
STORE_PATH = DATA_DIR / "linkedin_posts.json"

VALID_STATUSES = [
    "new",
    "irrelevant",
    "relevant",
    "outreach_dry_run",
    "outreach_sent",
    "manual_required",
    "skipped",
    "cap_reached",
]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def normalize_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    try:
        parts = urlsplit(url)
    except ValueError:
        return url.lower().rstrip("/")
    scheme = (parts.scheme or "https").lower()
    netloc = parts.netloc.lower()
    path = parts.path.rstrip("/")
    # Drop query/fragment: LinkedIn post URLs carry tracking params.
    return urlunsplit((scheme, netloc, path, "", "")).lower()


def make_post_id(url: str, provided: str = "") -> str:
    provided = (provided or "").strip()
    if provided:
        return provided if provided.startswith("li:") else f"li:{provided}"
    norm = normalize_url(url)
    digest = hashlib.sha1(norm.encode("utf-8")).hexdigest()[:12]
    return f"li:{digest}"


def load_store() -> dict:
    try:
        if STORE_PATH.is_file():
            data = json.loads(STORE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except (OSError, ValueError):
        pass
    return {}


def save_store(store: dict) -> None:
    STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STORE_PATH.write_text(json.dumps(store, indent=2, ensure_ascii=False), encoding="utf-8")


def find_by_url(store: dict, url: str) -> dict | None:
    norm = normalize_url(url)
    if not norm:
        return None
    for entry in store.values():
        if normalize_url(str(entry.get("url", ""))) == norm:
            return entry
    return None


def cmd_add(args: argparse.Namespace) -> int:
    if args.json_file and args.json_file != "-":
        raw = Path(args.json_file).read_text(encoding="utf-8")
    else:
        raw = sys.stdin.read()
    try:
        payload = json.loads(raw)
    except ValueError as exc:
        print(f"ERROR: invalid JSON input: {exc}", file=sys.stderr)
        return 1
    items = payload if isinstance(payload, list) else [payload]

    store = load_store()
    added = 0
    existing = 0
    now = now_iso()
    for item in items:
        if not isinstance(item, dict):
            print("WARNING: skipping non-object entry", file=sys.stderr)
            continue
        url = str(item.get("url", "")).strip()
        if not url:
            print("WARNING: skipping entry with missing url", file=sys.stderr)
            continue
        post_id = make_post_id(url, str(item.get("post_id", "")))
        if post_id in store or find_by_url(store, url) is not None:
            existing += 1
            print(f"existing: {post_id} {url}")
            continue
        status = str(item.get("status", "new")).strip().lower() or "new"
        if status not in VALID_STATUSES:
            status = "new"
        entry = {
            "post_id": post_id,
            "url": url,
            "author": str(item.get("author", "") or ""),
            "company": str(item.get("company", "") or ""),
            "posted_at": str(item.get("posted_at", "") or ""),
            "text": str(item.get("text", "") or ""),
            "contact_email": str(item.get("contact_email", "") or ""),
            "matched_keywords": item.get("matched_keywords", []) if isinstance(item.get("matched_keywords", []), list) else [],
            "relevance": str(item.get("relevance", "unknown") or "unknown"),
            "status": status,
            "notes": str(item.get("notes", "") or ""),
            "first_seen": now,
            "updated_at": now,
            "history": [{"status": status, "timestamp": now, "note": "added"}],
        }
        store[post_id] = entry
        added += 1
        print(f"new: {post_id} {url}")
    save_store(store)
    print(f"Added {added} new post(s); {existing} already known. Total stored: {len(store)}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    store = load_store()
    statuses = None
    if args.status:
        statuses = {s.strip().lower() for s in args.status.split(",") if s.strip()}
        invalid = statuses - set(VALID_STATUSES)
        if invalid:
            print(f"ERROR: invalid status filter: {', '.join(sorted(invalid))}", file=sys.stderr)
            return 1
    entries = list(store.values())
    if statuses:
        entries = [e for e in entries if e.get("status") in statuses]
    entries.sort(key=lambda e: str(e.get("updated_at", "")), reverse=True)
    if args.limit and args.limit > 0:
        entries = entries[: args.limit]
    if args.json:
        slim = [
            {k: e.get(k, "") for k in (
                "post_id", "url", "author", "company", "posted_at", "contact_email",
                "status", "relevance", "notes", "updated_at",
            )}
            for e in entries
        ]
        print(json.dumps(slim, indent=2, ensure_ascii=False))
        return 0
    if not entries:
        print("No LinkedIn posts stored.")
        return 0
    print(f"{'POST_ID':<16} {'STATUS':<17} {'RELEVANCE':<12} {'COMPANY':<22} URL")
    print("-" * 120)
    for e in entries:
        print(
            f"{str(e.get('post_id', ''))[:16]:<16} "
            f"{str(e.get('status', ''))[:17]:<17} "
            f"{str(e.get('relevance', ''))[:12]:<12} "
            f"{str(e.get('company', '') or '-')[:22]:<22} "
            f"{e.get('url', '')}"
        )
    print(f"\nTotal: {len(entries)}")
    return 0


def cmd_mark(args: argparse.Namespace) -> int:
    status = args.status.strip().lower()
    if status not in VALID_STATUSES:
        print(f"ERROR: invalid status '{args.status}'. Valid: {', '.join(VALID_STATUSES)}", file=sys.stderr)
        return 1
    store = load_store()
    entry = store.get(args.post_id)
    if entry is None:
        # Convenience: allow lookup by URL passed as the id.
        entry = find_by_url(store, args.post_id)
    if entry is None:
        print(f"ERROR: post '{args.post_id}' not found in {STORE_PATH}", file=sys.stderr)
        return 1
    now = now_iso()
    entry["status"] = status
    entry["updated_at"] = now
    if args.note is not None:
        entry["notes"] = args.note
    if args.email is not None:
        entry["contact_email"] = args.email
    if args.company is not None:
        entry["company"] = args.company
    if args.relevance is not None:
        entry["relevance"] = args.relevance
    history = entry.get("history")
    if not isinstance(history, list):
        history = []
    history.append({"status": status, "timestamp": now, "note": args.note or ""})
    entry["history"] = history
    save_store(store)
    print(f"Marked {entry.get('post_id')} -> {status}")
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    store = load_store()
    counts: dict[str, int] = {}
    for e in store.values():
        s = str(e.get("status", "unknown"))
        counts[s] = counts.get(s, 0) + 1
    print(json.dumps({"total": len(store), "by_status": counts}, indent=2))
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="LinkedIn hiring post store")
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="Add post(s) from JSON file or stdin")
    p_add.add_argument("--json-file", default="-", help="JSON file path (default: stdin)")

    p_list = sub.add_parser("list", help="List stored posts")
    p_list.add_argument("--status", help="Comma-separated status filter")
    p_list.add_argument("--limit", type=int, default=0)
    p_list.add_argument("--json", action="store_true")

    p_mark = sub.add_parser("mark", help="Update a post's status/fields")
    p_mark.add_argument("post_id")
    p_mark.add_argument("status")
    p_mark.add_argument("--note")
    p_mark.add_argument("--email")
    p_mark.add_argument("--company")
    p_mark.add_argument("--relevance", choices=["relevant", "not_relevant", "unknown"])

    sub.add_parser("stats", help="Show status counts")

    args = parser.parse_args()
    if args.command == "add":
        sys.exit(cmd_add(args))
    elif args.command == "list":
        sys.exit(cmd_list(args))
    elif args.command == "mark":
        sys.exit(cmd_mark(args))
    elif args.command == "stats":
        sys.exit(cmd_stats(args))


if __name__ == "__main__":
    main()
