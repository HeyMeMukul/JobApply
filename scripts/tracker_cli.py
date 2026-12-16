#!/usr/bin/env python3
"""CLI for application status tracking via SQLite.

Usage:
  python3 tracker_cli.py add <posting_id> <status> [note]
  python3 tracker_cli.py update <posting_id> <status> [note]
  python3 tracker_cli.py list [--status X] [--since DATE]
  python3 tracker_cli.py stale --days N

Statuses: scouted, matched, tailored, applied, viewed, interview, rejected, offer, ghosted
"""

import argparse
import os
import sqlite3
import sys
from datetime import datetime, timezone

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "tracker.db")

VALID_STATUSES = {
    "scouted", "matched", "tailored", "applied",
    "viewed", "interview", "rejected", "offer", "ghosted",
}
TERMINAL_STATUSES = {"rejected", "offer", "ghosted"}


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    _init_schema(conn)
    return conn


def _init_schema(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            posting_id TEXT PRIMARY KEY,
            company TEXT DEFAULT '',
            title TEXT DEFAULT '',
            status TEXT DEFAULT 'scouted',
            created_at TEXT DEFAULT '',
            updated_at TEXT DEFAULT ''
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            posting_id TEXT NOT NULL,
            status TEXT NOT NULL,
            note TEXT DEFAULT '',
            timestamp TEXT DEFAULT ''
        )
    """)
    conn.commit()


def cmd_add(args: argparse.Namespace) -> None:
    conn = get_db()
    now = datetime.now(timezone.utc).isoformat()
    status = args.status.lower()
    if status not in VALID_STATUSES:
        print(f"ERROR: Invalid status '{args.status}'. Valid: {', '.join(sorted(VALID_STATUSES))}", file=sys.stderr)
        sys.exit(1)

    existing = conn.execute("SELECT posting_id FROM applications WHERE posting_id = ?", (args.posting_id,)).fetchone()
    if existing:
        print(f"Application '{args.posting_id}' already exists. Use 'update' to change status.", file=sys.stderr)
        sys.exit(1)

    conn.execute(
        "INSERT INTO applications (posting_id, status, created_at, updated_at) VALUES (?, ?, ?, ?)",
        (args.posting_id, status, now, now),
    )
    conn.execute(
        "INSERT INTO events (posting_id, status, note, timestamp) VALUES (?, ?, ?, ?)",
        (args.posting_id, status, args.note or "", now),
    )
    conn.commit()
    conn.close()
    print(f"Added: {args.posting_id} -> {status}")


def cmd_update(args: argparse.Namespace) -> None:
    conn = get_db()
    now = datetime.now(timezone.utc).isoformat()
    status = args.status.lower()
    if status not in VALID_STATUSES:
        print(f"ERROR: Invalid status '{args.status}'. Valid: {', '.join(sorted(VALID_STATUSES))}", file=sys.stderr)
        sys.exit(1)

    existing = conn.execute("SELECT posting_id FROM applications WHERE posting_id = ?", (args.posting_id,)).fetchone()
    if not existing:
        print(f"Application '{args.posting_id}' not found. Use 'add' to create it.", file=sys.stderr)
        sys.exit(1)

    conn.execute(
        "UPDATE applications SET status = ?, updated_at = ? WHERE posting_id = ?",
        (status, now, args.posting_id),
    )
    conn.execute(
        "INSERT INTO events (posting_id, status, note, timestamp) VALUES (?, ?, ?, ?)",
        (args.posting_id, status, args.note or "", now),
    )
    conn.commit()
    conn.close()
    print(f"Updated: {args.posting_id} -> {status}")


def cmd_list(args: argparse.Namespace) -> None:
    conn = get_db()
    query = "SELECT posting_id, company, title, status, created_at, updated_at FROM applications WHERE 1=1"
    params: list[str] = []

    if args.status:
        valids = args.status.lower().split(",")
        for v in valids:
            if v.strip() not in VALID_STATUSES:
                print(f"ERROR: Invalid status filter '{v}'. Valid: {', '.join(sorted(VALID_STATUSES))}", file=sys.stderr)
                sys.exit(1)
        placeholders = ",".join("?" for _ in valids)
        query += f" AND status IN ({placeholders})"
        params.extend(v.strip() for v in valids)

    if args.since:
        query += " AND DATE(updated_at) >= DATE(?)"
        params.append(args.since)

    query += " ORDER BY updated_at DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()

    if not rows:
        print("No applications found.")
        return

    print(f"{'POSTING_ID':<45} {'STATUS':<12} {'UPDATED':<21} {'COMPANY':<20} TITLE")
    print("-" * 120)
    for r in rows:
        print(f"{r['posting_id']:<45} {r['status']:<12} {r['updated_at']:<21} {(r['company'] or '-')[:20]:<20} {(r['title'] or '-')[:50]}")
    print(f"\nTotal: {len(rows)}")


def cmd_stale(args: argparse.Namespace) -> None:
    conn = get_db()
    placeholders = ",".join("?" for _ in TERMINAL_STATUSES)
    params = list(TERMINAL_STATUSES) + [f"-{args.days} days"]
    rows = conn.execute(f"""
        SELECT posting_id, company, title, status, updated_at
        FROM applications
        WHERE status NOT IN ({placeholders})
        AND DATE(updated_at) <= DATE('now', ?)
        ORDER BY updated_at ASC
    """, params).fetchall()
    conn.close()

    if not rows:
        print(f"No stale applications (no update in {args.days}+ days, non-terminal).")
        return

    print(f"Stale applications (no update in {args.days}+ days):")
    print(f"{'POSTING_ID':<45} {'STATUS':<12} {'LAST_UPDATED':<21} {'COMPANY':<20} TITLE")
    print("-" * 120)
    for r in rows:
        print(f"{r['posting_id']:<45} {r['status']:<12} {r['updated_at']:<21} {(r['company'] or '-')[:20]:<20} {(r['title'] or '-')[:50]}")
    print(f"\nTotal: {len(rows)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Job application tracker")
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_add = subparsers.add_parser("add", help="Add a new application")
    p_add.add_argument("posting_id")
    p_add.add_argument("status")
    p_add.add_argument("note", nargs="?", default="")

    p_update = subparsers.add_parser("update", help="Update application status")
    p_update.add_argument("posting_id")
    p_update.add_argument("status")
    p_update.add_argument("note", nargs="?", default="")

    p_list = subparsers.add_parser("list", help="List applications")
    p_list.add_argument("--status", help="Filter by status (comma-separated)")
    p_list.add_argument("--since", help="Only show updates since DATE (YYYY-MM-DD)")

    p_stale = subparsers.add_parser("stale", help="Find stale applications")
    p_stale.add_argument("--days", type=int, required=True, help="Number of days without update")

    args = parser.parse_args()

    if args.command == "add":
        cmd_add(args)
    elif args.command == "update":
        cmd_update(args)
    elif args.command == "list":
        cmd_list(args)
    elif args.command == "stale":
        cmd_stale(args)


if __name__ == "__main__":
    main()
