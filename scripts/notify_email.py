#!/usr/bin/env python3
"""Send job-match email digests, test emails, or cycle summaries.

Usage:
  python3 scripts/notify_email.py --test [--dry-run] [--to addr]
  python3 scripts/notify_email.py --digest [--dry-run] [--max N] [--threshold N] [--to addr]
  python3 scripts/notify_email.py --summary --summary-file FILE [--subject TEXT] [--dry-run]
  python3 scripts/notify_email.py --status

Credentials are loaded from .creds.sh (or environment variables). Existing
EMAIL_TO is used unless --to is passed. Already-emailed posting_ids are tracked
in data/emailed_postings.json so each match is only sent once. Dry runs write
.eml previews to data/email_previews/ and do not update the emailed state.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import email_utils as eu


def load_config() -> dict:
    cfg = eu.load_json(eu.DATA_DIR / "config.json", {})
    return cfg if isinstance(cfg, dict) else {}


def resolve_addresses(args: argparse.Namespace, creds: dict[str, str], dry_run: bool) -> tuple[str, str]:
    to_raw = args.to or creds.get("EMAIL_TO") or ""
    from_addr = creds.get("EMAIL_FROM") or creds.get("SMTP_USER") or ""
    if dry_run:
        if not to_raw:
            to_raw = "preview@localhost"
        if not from_addr:
            from_addr = "jobapply@localhost"
    if not to_raw:
        raise SystemExit(
            "ERROR: EMAIL_TO is not set. Add EMAIL_TO/EMAIL_FROM to .creds.sh "
            "or pass --to."
        )
    try:
        eu.split_recipients(to_raw)
    except ValueError as exc:
        raise SystemExit(f"ERROR: {exc}") from exc
    if not from_addr:
        raise SystemExit(
            "ERROR: EMAIL_FROM (or SMTP_USER) is not set. Add it to .creds.sh."
        )
    return from_addr, to_raw


def compose_digest(selected: list[dict], total_pending: int, threshold: float, profile_name: str) -> tuple[str, str, str]:
    date_str = eu.today_utc()
    subject = f"JobApply: {len(selected)} new job match{'es' if len(selected) != 1 else ''} ({date_str})"

    lines = [
        f"Hi {profile_name or 'there'},",
        "",
        f"New job matches at or above score {threshold:g} (showing {len(selected)} of {total_pending} pending):",
        "",
    ]
    rows_html = []
    for i, m in enumerate(selected, start=1):
        title = str(m.get("title", "Untitled role"))
        company = str(m.get("company", "Unknown company"))
        score = m.get("score", 0)
        url = str(m.get("url", "") or "")
        skills = ", ".join(str(s) for s in (m.get("matched_skills") or [])[:8])
        flag = str(m.get("flag", "") or "")
        lines.append(f"{i}. {title} — {company} (score {score})")
        if skills:
            lines.append(f"   Matched skills: {skills}")
        if flag:
            lines.append(f"   NOTE: flagged by matcher — {flag}")
        if url:
            lines.append(f"   Apply: {url}")
        lines.append("")

        safe_url = html.escape(url, quote=True)
        title_html = (
            f'<a href="{safe_url}">{html.escape(title)}</a>' if url.startswith(("http://", "https://")) else html.escape(title)
        )
        flag_html = (
            f'<div style="color:#b45309;font-size:13px">⚠ {html.escape(flag)}</div>' if flag else ""
        )
        rows_html.append(
            "<tr>"
            f"<td style='padding:8px;border-bottom:1px solid #ddd'><b>{title_html}</b><br>"
            f"<span style='color:#555'>{html.escape(company)}</span>{flag_html}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #ddd;text-align:center'><b>{html.escape(str(score))}</b></td>"
            f"<td style='padding:8px;border-bottom:1px solid #ddd'>{html.escape(skills) or '—'}</td>"
            "</tr>"
        )

    lines.extend(
        [
            f"--",
            f"Sent by the JobApply pipeline. Threshold: {threshold:g}.",
            "To stop digest emails, set \"email_notifications\": false in data/config.json.",
        ]
    )
    text = "\n".join(lines)
    body_html = (
        "<html><body style='font-family:Arial,sans-serif;font-size:14px;color:#222'>"
        f"<p>Hi {html.escape(profile_name or 'there')},</p>"
        f"<p>New job matches at or above score <b>{html.escape(str(threshold))}</b> "
        f"(showing {len(selected)} of {total_pending} pending):</p>"
        "<table style='border-collapse:collapse;width:100%;max-width:760px'>"
        "<thead><tr style='text-align:left;background:#f3f4f6'>"
        "<th style='padding:8px'>Role / Company</th>"
        "<th style='padding:8px;text-align:center'>Score</th>"
        "<th style='padding:8px'>Matched skills</th>"
        "</tr></thead><tbody>"
        + "".join(rows_html)
        + "</tbody></table>"
        "<p style='color:#666;font-size:12px'>Sent by the JobApply pipeline. "
        "To stop digest emails, set <code>\"email_notifications\": false</code> in data/config.json.</p>"
        "</body></html>"
    )
    return subject, text, body_html


def cmd_digest(args: argparse.Namespace) -> int:
    cfg = load_config()
    creds = eu.load_creds()
    dry_run = bool(args.dry_run or cfg.get("email_dry_run", False))
    threshold = float(args.threshold if args.threshold is not None else cfg.get("match_threshold", 35))
    max_n = int(args.max if args.max is not None else cfg.get("email_digest_max", 20))
    if max_n < 1:
        raise SystemExit("ERROR: --max must be >= 1")

    matches = eu.load_json(eu.DATA_DIR / "matches.json", [])
    if not isinstance(matches, list):
        raise SystemExit("ERROR: data/matches.json is not a list; run the matcher first.")

    emailed = eu.load_json(eu.DATA_DIR / "emailed_postings.json", {})
    if not isinstance(emailed, dict):
        emailed = {}

    pending = []
    for m in matches:
        if not isinstance(m, dict):
            continue
        pid = str(m.get("posting_id", ""))
        if not pid or pid in emailed:
            continue
        try:
            score = float(m.get("score", 0))
        except (TypeError, ValueError):
            continue
        if score >= threshold:
            pending.append(m)

    pending.sort(key=lambda m: (-float(m.get("score", 0)), str(m.get("posting_id", ""))))
    selected = pending[:max_n]
    if not selected:
        print(f"No new matches at or above threshold {threshold:g}; nothing to email.")
        return 0

    profile = eu.load_json(eu.DATA_DIR / "profile.json", {})
    profile_name = str(profile.get("name", "")).strip() if isinstance(profile, dict) else ""

    from_addr, to_raw = resolve_addresses(args, creds, dry_run)
    subject, text, body_html = compose_digest(selected, len(pending), threshold, profile_name)
    msg = eu.build_message(from_addr, to_raw, subject, text, body_html)

    posting_ids = [str(m.get("posting_id", "")) for m in selected]
    log_entry = {
        "timestamp": eu.now_iso(),
        "kind": "digest",
        "to": to_raw,
        "subject": subject,
        "posting_ids": posting_ids,
        "count": len(selected),
        "dry_run": dry_run,
    }
    try:
        result = eu.send_message(
            msg,
            dry_run=dry_run,
            preview_dir=eu.DATA_DIR / "email_previews",
            preview_name=f"digest_{eu.today_utc()}.eml",
        )
    except Exception as exc:
        log_entry.update({"status": "failed", "error": f"{type(exc).__name__}: {exc}"})
        eu.append_email_log(log_entry)
        print(f"ERROR: failed to send digest: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    log_entry["status"] = result.get("status", "sent")
    if result.get("preview"):
        log_entry["preview"] = result["preview"]
    eu.append_email_log(log_entry)

    if not dry_run:
        stamp = eu.now_iso()
        for pid in posting_ids:
            emailed[pid] = stamp
        eu.save_json(eu.DATA_DIR / "emailed_postings.json", emailed)

    if dry_run:
        print(
            f"DRY RUN: digest with {len(selected)} matches saved to {result.get('preview')} "
            f"(emailed state NOT updated)."
        )
    else:
        print(
            f"Sent digest with {len(selected)} matches to {to_raw} "
            f"({len(pending) - len(selected)} more pending for next digest)."
        )
    return 0


def cmd_test(args: argparse.Namespace) -> int:
    cfg = load_config()
    creds = eu.load_creds()
    dry_run = bool(args.dry_run or cfg.get("email_dry_run", False))
    from_addr, to_raw = resolve_addresses(args, creds, dry_run)
    subject = f"JobApply email test ({eu.today_utc()})"
    text = (
        "This is a test email from your JobApply pipeline.\n\n"
        f"SMTP host: {creds.get('SMTP_HOST', '(not set)')}\n"
        f"Match threshold: {cfg.get('match_threshold', 35)}\n"
        f"Email notifications: {cfg.get('email_notifications', True)}\n\n"
        "If you are reading this, SMTP delivery works."
    )
    msg = eu.build_message(from_addr, to_raw, subject, text)
    log_entry = {
        "timestamp": eu.now_iso(),
        "kind": "test",
        "to": to_raw,
        "subject": subject,
        "dry_run": dry_run,
    }
    try:
        result = eu.send_message(
            msg,
            dry_run=dry_run,
            preview_dir=eu.DATA_DIR / "email_previews",
            preview_name=f"test_{eu.today_utc()}.eml",
        )
    except Exception as exc:
        log_entry.update({"status": "failed", "error": f"{type(exc).__name__}: {exc}"})
        eu.append_email_log(log_entry)
        print(f"ERROR: failed to send test email: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    log_entry["status"] = result.get("status", "sent")
    if result.get("preview"):
        log_entry["preview"] = result["preview"]
    eu.append_email_log(log_entry)
    if dry_run:
        print(f"DRY RUN: test email saved to {result.get('preview')}")
    else:
        print(f"Sent test email to {to_raw}")
    return 0


def cmd_summary(args: argparse.Namespace) -> int:
    cfg = load_config()
    creds = eu.load_creds()
    dry_run = bool(args.dry_run or cfg.get("email_dry_run", False))
    summary_path = Path(args.summary_file)
    if not summary_path.is_file():
        raise SystemExit(f"ERROR: summary file not found: {summary_path}")
    body = summary_path.read_text(encoding="utf-8").strip()
    if not body:
        raise SystemExit("ERROR: summary file is empty")
    from_addr, to_raw = resolve_addresses(args, creds, dry_run)
    subject = args.subject or f"JobApply cycle summary ({eu.today_utc()})"
    msg = eu.build_message(from_addr, to_raw, subject, body)
    log_entry = {
        "timestamp": eu.now_iso(),
        "kind": "summary",
        "to": to_raw,
        "subject": subject,
        "dry_run": dry_run,
    }
    try:
        result = eu.send_message(
            msg,
            dry_run=dry_run,
            preview_dir=eu.DATA_DIR / "email_previews",
            preview_name=f"summary_{eu.today_utc()}.eml",
        )
    except Exception as exc:
        log_entry.update({"status": "failed", "error": f"{type(exc).__name__}: {exc}"})
        eu.append_email_log(log_entry)
        print(f"ERROR: failed to send summary email: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    log_entry["status"] = result.get("status", "sent")
    if result.get("preview"):
        log_entry["preview"] = result["preview"]
    eu.append_email_log(log_entry)
    if dry_run:
        print(f"DRY RUN: summary email saved to {result.get('preview')}")
    else:
        print(f"Sent cycle summary to {to_raw}")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    cfg = load_config()
    creds = eu.load_creds()
    emailed = eu.load_json(eu.DATA_DIR / "emailed_postings.json", {})
    matches = eu.load_json(eu.DATA_DIR / "matches.json", [])
    threshold = float(cfg.get("match_threshold", 35))
    pending = 0
    if isinstance(matches, list) and isinstance(emailed, dict):
        for m in matches:
            if not isinstance(m, dict):
                continue
            pid = str(m.get("posting_id", ""))
            try:
                score = float(m.get("score", 0))
            except (TypeError, ValueError):
                continue
            if pid and pid not in emailed and score >= threshold:
                pending += 1
    print(json.dumps({
        "creds_file": str(eu.CREDS_PATH),
        "creds_file_exists": eu.CREDS_PATH.is_file(),
        "smtp_host": creds.get("SMTP_HOST", ""),
        "smtp_user_set": bool(creds.get("SMTP_USER")),
        "smtp_pass_set": bool(creds.get("SMTP_PASS")),
        "email_from": creds.get("EMAIL_FROM", ""),
        "email_to": creds.get("EMAIL_TO", ""),
        "email_notifications": cfg.get("email_notifications", True),
        "email_dry_run": cfg.get("email_dry_run", False),
        "match_threshold": threshold,
        "emailed_count": len(emailed) if isinstance(emailed, dict) else 0,
        "pending_matches": pending,
    }, indent=2))
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="JobApply email notifications")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--digest", action="store_true", help="Email new matches above threshold")
    mode.add_argument("--test", action="store_true", help="Send a test email")
    mode.add_argument("--summary", action="store_true", help="Email a cycle summary file")
    mode.add_argument("--status", action="store_true", help="Show email config/dedupe status")
    parser.add_argument("--dry-run", action="store_true", help="Write .eml preview instead of sending")
    parser.add_argument("--to", help="Override EMAIL_TO recipient(s)")
    parser.add_argument("--max", type=int, default=None, help="Max matches in digest")
    parser.add_argument("--threshold", type=float, default=None, help="Minimum score")
    parser.add_argument("--summary-file", help="File containing summary text")
    parser.add_argument("--subject", help="Subject for --summary")

    args = parser.parse_args()
    if args.digest:
        sys.exit(cmd_digest(args))
    elif args.test:
        sys.exit(cmd_test(args))
    elif args.summary:
        if not args.summary_file:
            parser.error("--summary requires --summary-file")
        sys.exit(cmd_summary(args))
    elif args.status:
        sys.exit(cmd_status(args))


if __name__ == "__main__":
    main()
