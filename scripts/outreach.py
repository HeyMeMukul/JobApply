#!/usr/bin/env python3
"""Draft (dry-run) or send a LinkedIn-post outreach email with CV attached.

Usage:
  python3 scripts/outreach.py send \
      --to hiring@example.com --company "Example Corp" \
      --post-url "https://www.linkedin.com/posts/..." \
      --subject "Application: Security Engineer" \
      --body-file data/outreach/drafts/li_xxx.txt \
      [--posting-id <id>] [--cv path] [--no-attach] [--dry-run]

Safety / guardrails:
  * data/config.json "outreach_dry_run": true (default) means NO email is sent;
    only a .eml preview is written under data/outreach/dry_run/.
  * Never sends to an address that does not look like a valid email.
  * Requires an explicit --post-url; one successful send per post URL.
  * Rate-limits repeat emails to the same address within 14 days.
  * Enforces "daily_outreach_cap" for real sends (UTC day).
  * Logs attempts in data/outreach_log.json (gitignored).

Exit codes: 0 ok, 2 blocked by guardrail/dedupe/cap, 1 error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))

import email_utils as eu

OUTREACH_LOG = eu.DATA_DIR / "outreach_log.json"
DRAFTS_DIR = eu.DATA_DIR / "outreach" / "drafts"
DRY_RUN_DIR = eu.DATA_DIR / "outreach" / "dry_run"
LINKEDIN_STORE = eu.DATA_DIR / "linkedin_posts.json"


def load_config() -> dict:
    cfg = eu.load_json(eu.DATA_DIR / "config.json", {})
    return cfg if isinstance(cfg, dict) else {}


def normalize_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    try:
        parts = urlsplit(url)
    except ValueError:
        return url.lower().rstrip("/")
    return urlunsplit(
        ((parts.scheme or "https").lower(), parts.netloc.lower(), parts.path.rstrip("/"), "", "")
    ).lower()


def parse_ts(ts: str) -> datetime | None:
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except (ValueError, TypeError):
        return None


def resolve_cv(profile: dict, explicit: str | None, posting_id: str | None) -> list[Path]:
    attachments: list[Path] = []
    cv_path: Path | None = None
    if explicit:
        cv_path = Path(explicit)
        if not cv_path.is_absolute():
            candidate = eu.ROOT / cv_path
            cv_path = candidate if candidate.is_file() else cv_path
    elif posting_id:
        tailored = eu.DATA_DIR / "applications" / posting_id / "cv.pdf"
        if tailored.is_file():
            cv_path = tailored
            cover = eu.DATA_DIR / "applications" / posting_id / "cover.pdf"
            if cover.is_file():
                attachments.append(cover)
    if cv_path is None:
        source = ""
        if isinstance(profile, dict):
            src_docs = profile.get("_source_documents")
            if isinstance(src_docs, dict):
                source = str(src_docs.get("resume", "") or "")
        candidates: list[Path] = []
        if source:
            p = Path(source)
            if p.is_absolute():
                candidates.append(p)
            else:
                candidates.extend([eu.ROOT / p, eu.DATA_DIR / p, eu.DATA_DIR / "sources" / p])
        candidates.extend([eu.ROOT / "resume.pdf", eu.DATA_DIR / "resume.pdf"])
        for c in candidates:
            if c.is_file():
                cv_path = c
                break
    if cv_path is None:
        raise SystemExit(
            "ERROR: no resume/CV file found to attach. Pass --cv <path>, add a resume "
            "path under profile._source_documents.resume, or use --no-attach."
        )
    if not cv_path.is_file():
        raise SystemExit(f"ERROR: CV file not found: {cv_path}")
    attachments.insert(0, cv_path)
    return attachments


def update_linkedin_post(post_url: str, status: str, subject: str) -> None:
    store = eu.load_json(LINKEDIN_STORE, {})
    if not isinstance(store, dict):
        return
    norm = normalize_url(post_url)
    now = eu.now_iso()
    changed = False
    for entry in store.values():
        if not isinstance(entry, dict):
            continue
        if normalize_url(str(entry.get("url", ""))) == norm:
            entry["status"] = status
            entry["updated_at"] = now
            entry["notes"] = f"Outreach email ({status}): {subject}"
            history = entry.get("history")
            if not isinstance(history, list):
                history = []
            history.append({"status": status, "timestamp": now, "note": subject})
            entry["history"] = history
            changed = True
    if changed:
        eu.save_json(LINKEDIN_STORE, store)


def append_outreach_log(entry: dict) -> None:
    log = eu.load_json(OUTREACH_LOG, [])
    if not isinstance(log, list):
        log = []
    log.append(entry)
    eu.save_json(OUTREACH_LOG, log)


def cmd_send(args: argparse.Namespace) -> int:
    cfg = load_config()
    creds = eu.load_creds()
    dry_run = bool(args.dry_run or cfg.get("outreach_dry_run", True))
    cap = int(cfg.get("daily_outreach_cap", 5))

    try:
        to_addr = eu.validate_email(args.to)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    company = (args.company or "").strip()
    if not company:
        print("ERROR: --company is required", file=sys.stderr)
        return 1
    post_url = (args.post_url or "").strip()
    if not post_url:
        print("ERROR: --post-url is required (dedupe key)", file=sys.stderr)
        return 1
    subject = eu.clean_header(args.subject or "")
    if not subject:
        print("ERROR: --subject is required", file=sys.stderr)
        return 1
    if len(subject) > 200:
        print("ERROR: subject too long (max 200 chars)", file=sys.stderr)
        return 1

    body_path = Path(args.body_file)
    if not body_path.is_file():
        print(f"ERROR: body file not found: {body_path}", file=sys.stderr)
        return 1
    body = body_path.read_text(encoding="utf-8").strip()
    if not body:
        print("ERROR: body file is empty", file=sys.stderr)
        return 1
    if len(body) > 5000:
        print("ERROR: email body too long (max 5000 chars); keep outreach short and specific", file=sys.stderr)
        return 1

    # --- dedupe / cap checks against prior *sent* entries ---
    log = eu.load_json(OUTREACH_LOG, [])
    if not isinstance(log, list):
        log = []
    norm_post = normalize_url(post_url)
    now_dt = datetime.now(timezone.utc)
    today = now_dt.strftime("%Y-%m-%d")
    sent_today = 0
    for entry in log:
        if not isinstance(entry, dict) or entry.get("status") != "sent":
            continue
        ts = parse_ts(entry.get("timestamp", ""))
        if ts and ts.strftime("%Y-%m-%d") == today:
            sent_today += 1
        if norm_post and normalize_url(str(entry.get("post_url", ""))) == norm_post:
            print(
                f"BLOCKED: outreach already sent for this post URL at {entry.get('timestamp')}",
                file=sys.stderr,
            )
            return 2
        same_to = str(entry.get("to", "")).strip().lower() == to_addr.lower()
        same_company = str(entry.get("company", "")).strip().lower() == company.lower()
        if same_to and same_company and ts and ts >= now_dt - timedelta(days=14):
            print(
                f"BLOCKED: already emailed {to_addr} for {company} within the last 14 days",
                file=sys.stderr,
            )
            return 2
    if not dry_run and sent_today >= cap:
        print(
            f"CAP_REACHED: daily outreach cap reached ({sent_today}/{cap} sent today)",
            file=sys.stderr,
        )
        return 2

    # --- attachments ---
    attachments: list[Path] = []
    if not args.no_attach:
        attachments = resolve_cv(eu.load_json(eu.DATA_DIR / "profile.json", {}), args.cv, args.posting_id)

    # --- build message ---
    from_addr = creds.get("EMAIL_FROM") or creds.get("SMTP_USER") or ""
    if not from_addr:
        if dry_run:
            from_addr = "jobapply@localhost"
        else:
            print("ERROR: EMAIL_FROM (or SMTP_USER) is not set in .creds.sh", file=sys.stderr)
            return 1

    msg = eu.build_message(
        from_addr,
        [to_addr],
        subject,
        body,
        attachments=attachments,
    )

    slug = re.sub(r"[^a-z0-9]+", "-", company.lower()).strip("-") or "company"
    preview_name = f"outreach_{today}_{slug}.eml"
    log_entry = {
        "timestamp": eu.now_iso(),
        "kind": "linkedin_outreach",
        "company": company,
        "to": to_addr,
        "post_url": post_url,
        "subject": subject,
        "attachments": [str(p) for p in attachments],
        "dry_run": dry_run,
        "posting_id": args.posting_id or "",
    }
    try:
        result = eu.send_message(
            msg,
            dry_run=dry_run,
            preview_dir=DRY_RUN_DIR,
            preview_name=preview_name,
        )
    except Exception as exc:
        log_entry.update({"status": "failed", "error": f"{type(exc).__name__}: {exc}"})
        append_outreach_log(log_entry)
        print(f"ERROR: failed to send outreach email: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    status = result.get("status", "sent")
    log_entry["status"] = status
    if result.get("preview"):
        log_entry["preview"] = result["preview"]
    append_outreach_log(log_entry)

    update_linkedin_post(
        post_url,
        "outreach_dry_run" if dry_run else "outreach_sent",
        subject,
    )

    out = {
        "status": status,
        "company": company,
        "to": to_addr,
        "subject": subject,
        "attachments": [p.name for p in attachments],
        "sent_today": sent_today if dry_run else sent_today + 1,
        "daily_outreach_cap": cap,
    }
    if result.get("preview"):
        out["preview"] = result["preview"]
    print(json.dumps(out, indent=2))
    if dry_run:
        print(
            "DRY RUN: no email sent (config outreach_dry_run is true or --dry-run passed). "
            f"Review the preview, then set \"outreach_dry_run\": false in data/config.json to send.",
            file=sys.stderr,
        )
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="JobApply LinkedIn outreach email")
    sub = parser.add_subparsers(dest="command", required=True)

    p_send = sub.add_parser("send", help="Draft (dry-run) or send an outreach email")
    p_send.add_argument("--to", required=True)
    p_send.add_argument("--company", required=True)
    p_send.add_argument("--post-url", required=True)
    p_send.add_argument("--subject", required=True)
    p_send.add_argument("--body-file", required=True)
    p_send.add_argument("--posting-id", help="Tailored application id; attaches its cv.pdf/cover.pdf if present")
    p_send.add_argument("--cv", help="Explicit CV/resume path to attach")
    p_send.add_argument("--no-attach", action="store_true", help="Do not attach resume (not recommended)")
    p_send.add_argument("--dry-run", action="store_true")

    args = parser.parse_args()
    if args.command == "send":
        sys.exit(cmd_send(args))


if __name__ == "__main__":
    main()
