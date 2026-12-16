#!/usr/bin/env python3
"""Shared SMTP / credential helpers for JobApply email scripts.

Credentials are read from, in order of precedence:
  1. Environment variables (SMTP_HOST, SMTP_USER, SMTP_PASS, ...)
  2. <repo>/.creds.sh (simple KEY=VALUE / export KEY=VALUE lines)

The .creds.sh file is parsed as data and never executed. Secrets are never
printed or logged by this module.
"""

from __future__ import annotations

import mimetypes
import os
import re
import smtplib
import ssl
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("JOBAPPLY_DATA_DIR", str(ROOT / "data")))
CREDS_PATH = Path(os.environ.get("JOBAPPLY_CREDS", str(ROOT / ".creds.sh")))

CRED_KEYS = (
    "SMTP_HOST",
    "SMTP_PORT",
    "SMTP_SECURITY",
    "SMTP_USER",
    "SMTP_PASS",
    "EMAIL_FROM",
    "EMAIL_TO",
)

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def today_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def log_event(message: str) -> None:
    """Log to stderr so cron/stdout stay machine-friendly."""
    import sys

    print(message, file=sys.stderr)


def read_creds_file(path: Path | None = None) -> dict[str, str]:
    path = Path(path or CREDS_PATH)
    creds: dict[str, str] = {}
    if not path.is_file():
        return creds
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if key not in CRED_KEYS:
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        else:
            # Strip an unquoted trailing inline comment: "value   # comment"
            value = re.split(r"\s+#", value, maxsplit=1)[0].strip()
        creds[key] = value
    return creds


def load_creds() -> dict[str, str]:
    creds = read_creds_file()
    for key in CRED_KEYS:
        env_val = os.environ.get(key)
        if env_val is not None and env_val != "":
            creds[key] = env_val
    return creds


def clean_header(value: str) -> str:
    """Prevent header injection by removing CR/LF and control characters."""
    return re.sub(r"[\r\n\x00-\x1f]+", " ", str(value)).strip()


def split_recipients(value: str) -> list[str]:
    raw = value or ""
    if isinstance(raw, (list, tuple)):
        parts = list(raw)
    else:
        parts = re.split(r"[,;]", str(raw))
    recipients = [p.strip() for p in parts if p.strip()]
    if not recipients:
        raise ValueError("No recipient email address configured")
    for addr in recipients:
        if not EMAIL_RE.match(addr):
            raise ValueError(f"Invalid recipient email address: {addr!r}")
    return recipients


def validate_email(addr: str) -> str:
    addr = (addr or "").strip()
    if not EMAIL_RE.match(addr):
        raise ValueError(f"Invalid email address: {addr!r}")
    return addr


def build_message(
    from_addr: str,
    to_addrs: list[str] | str,
    subject: str,
    body_text: str,
    body_html: str | None = None,
    attachments: list[str | Path] | None = None,
) -> EmailMessage:
    if isinstance(to_addrs, str):
        to_addrs = split_recipients(to_addrs)
    msg = EmailMessage()
    msg["From"] = clean_header(from_addr)
    msg["To"] = ", ".join(clean_header(a) for a in to_addrs)
    msg["Subject"] = clean_header(subject)
    msg.set_content(body_text or "")
    if body_html:
        msg.add_alternative(body_html, subtype="html")

    for att in attachments or []:
        path = Path(att)
        if not path.is_file():
            raise FileNotFoundError(f"Attachment not found: {path}")
        ctype, encoding = mimetypes.guess_type(str(path))
        if ctype is None or encoding is not None:
            ctype = "application/octet-stream"
        maintype, subtype = ctype.split("/", 1)
        msg.add_attachment(
            path.read_bytes(),
            maintype=maintype,
            subtype=subtype,
            filename=path.name,
        )
    return msg


def send_message(
    msg: EmailMessage,
    dry_run: bool = False,
    preview_dir: Path | None = None,
    preview_name: str | None = None,
) -> dict:
    """Send an EmailMessage or save a .eml preview when dry_run is true."""
    if dry_run:
        out_dir = Path(preview_dir or (DATA_DIR / "email_previews"))
        out_dir.mkdir(parents=True, exist_ok=True)
        if preview_name:
            safe = re.sub(r"[^A-Za-z0-9._-]+", "_", preview_name).strip("_") or "email.eml"
            if not safe.endswith(".eml"):
                safe += ".eml"
        else:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            safe = f"{stamp}_{os.getpid()}.eml"
        preview_path = out_dir / safe
        preview_path.write_bytes(msg.as_bytes())
        return {"status": "dry_run", "preview": str(preview_path)}

    creds = load_creds()
    host = creds.get("SMTP_HOST", "").strip()
    if not host:
        raise RuntimeError(
            f"SMTP_HOST is not configured. Create {CREDS_PATH} from .creds.sh.example "
            "or export SMTP_HOST/SMTP_USER/SMTP_PASS."
        )
    try:
        port = int(creds.get("SMTP_PORT", "587") or "587")
    except ValueError as exc:
        raise RuntimeError("SMTP_PORT must be an integer") from exc

    user = creds.get("SMTP_USER", "").strip()
    password = creds.get("SMTP_PASS", "")
    security = creds.get("SMTP_SECURITY", "").strip().lower()
    if not security:
        security = "ssl" if port == 465 else "starttls"

    context = ssl.create_default_context()
    timeout = 30
    if security == "ssl":
        client = smtplib.SMTP_SSL(host, port, timeout=timeout, context=context)
    else:
        client = smtplib.SMTP(host, port, timeout=timeout)
    try:
        if security == "starttls":
            client.ehlo()
            client.starttls(context=context)
            client.ehlo()
        if user and password:
            client.login(user, password)
        client.send_message(msg)
    finally:
        try:
            client.quit()
        except Exception:
            try:
                client.close()
            except Exception:
                pass
    return {"status": "sent", "smtp_host": host}


def load_json(path: Path, default):
    import json

    try:
        if not path.is_file():
            return default
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save_json(path: Path, data) -> None:
    import json

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def append_email_log(entry: dict) -> None:
    log_path = DATA_DIR / "email_log.json"
    log = load_json(log_path, [])
    if not isinstance(log, list):
        log = []
    log.append(entry)
    save_json(log_path, log)
