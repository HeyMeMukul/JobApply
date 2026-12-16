#!/usr/bin/env bash
# Bootstrap / verify a JobApply installation.
#
# Usage:
#   ./scripts/bootstrap.sh                  # create dirs/templates and verify
#   ./scripts/bootstrap.sh --auto-install   # also install missing CLI tools/browser/pypdf
#   ./scripts/bootstrap.sh --check          # read-only verification, no changes
#
# Safe to re-run. Never overwrites an existing .creds.sh or data/profile.json.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

AUTO_INSTALL=0
CHECK_ONLY=0
for arg in "$@"; do
  case "$arg" in
    --auto-install) AUTO_INSTALL=1 ;;
    --check) CHECK_ONLY=1 ;;
    -h|--help)
      sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "ERROR: unknown argument: $arg (use --auto-install, --check, or --help)" >&2
      exit 2
      ;;
  esac
done

have() { command -v "$1" >/dev/null 2>&1; }
info() { printf '%s\n' "$*"; }
warn() { printf 'WARN: %s\n' "$*" >&2; }

export PATH="$HOME/.opencode/bin:$HOME/.local/bin:/usr/local/bin:$PATH"

PY_OK=0
if have python3; then
  PY_OK=1
fi

if [ "$CHECK_ONLY" -eq 0 ]; then
  mkdir -p data/logs data/outreach/drafts data/outreach/dry_run data/email_previews

  if [ ! -f .creds.sh ]; then
    if [ -f .creds.sh.example ]; then
      cp .creds.sh.example .creds.sh
      chmod 600 .creds.sh
      CREDS_CREATED=1
    else
      warn ".creds.sh.example missing; cannot create .creds.sh placeholder"
    fi
  else
    chmod 600 .creds.sh 2>/dev/null || true
  fi

  if [ ! -f data/profile.json ] && [ -f data/profile.json.template ]; then
    cp data/profile.json.template data/profile.json
    PROFILE_CREATED=1
  fi

  if [ ! -f data/config.json ]; then
    cat > data/config.json <<'JSON'
{
  "match_threshold": 35,
  "daily_application_cap": 10,
  "dry_run": true,
  "auto_discover": true,
  "email_notifications": true,
  "email_digest_max": 20,
  "email_dry_run": false,
  "linkedin_research": true,
  "linkedin_outreach": true,
  "outreach_dry_run": true,
  "daily_outreach_cap": 5
}
JSON
  fi
fi

# ------------------------- optional auto-install -------------------------
if [ "$AUTO_INSTALL" -eq 1 ] && [ "$CHECK_ONLY" -eq 0 ]; then
  if ! have opencode && [ ! -x "$HOME/.opencode/bin/opencode" ]; then
    if have curl; then
      info "Installing OpenCode..."
      curl -fsSL https://opencode.ai/install | bash || warn "OpenCode auto-install failed; install manually: curl -fsSL https://opencode.ai/install | bash"
    else
      warn "curl not found; cannot auto-install OpenCode"
    fi
  fi
  if ! have agy && [ ! -x "$HOME/.local/bin/agy" ]; then
    if have curl; then
      info "Installing Antigravity CLI (agy)..."
      curl -fsSL https://antigravity.google/cli/install.sh | bash || warn "Antigravity CLI auto-install failed; install manually: curl -fsSL https://antigravity.google/cli/install.sh | bash"
    else
      warn "curl not found; cannot auto-install Antigravity CLI"
    fi
  fi

  if have npx; then
    if ls "$HOME/.cache/ms-playwright"/chromium-* >/dev/null 2>&1; then
      info "Playwright Chromium already installed."
    else
      info "Installing Playwright Chromium (needed for browser apply / LinkedIn research)..."
      npx -y playwright@latest install chromium || warn "Playwright Chromium install failed; run: npx -y playwright@latest install chromium"
    fi
  else
    warn "npx not found; install Node.js 18+ to use Playwright MCP (npx -y playwright@latest install chromium)"
  fi

  if [ "$PY_OK" -eq 1 ] && ! python3 -c "import pypdf" >/dev/null 2>&1; then
    info "Installing optional pypdf..."
    python3 -m pip install --user --break-system-packages pypdf >/dev/null 2>&1 \
      || python3 -m pip install --user pypdf >/dev/null 2>&1 \
      || warn "Could not auto-install pypdf (optional); install with: pip install pypdf"
  fi
fi

# ------------------------------ validation ------------------------------
PY_STATUS="MISSING"
if [ "$PY_OK" -eq 1 ]; then
  PY_STATUS="$(python3 --version 2>&1)"
  if python3 -m py_compile scripts/*.py scripts/sources/*.py tools/*.py 2>/tmp/opencode/bootstrap_pycompile.err; then
    PY_COMPILE="OK"
  else
    PY_COMPILE="FAILED"
    warn "Python syntax check failed:"
    cat /tmp/opencode/bootstrap_pycompile.err >&2 || true
  fi
  rm -f /tmp/opencode/bootstrap_pycompile.err
  JSON_STATUS="$(python3 - <<'PY'
import json, pathlib
files = ["opencode.json", ".agents/mcp_config.json", "data/config.json",
         "data/companies.json", "data/profile.json.template"]
bad = []
for name in files:
    p = pathlib.Path(name)
    if not p.exists():
        bad.append(f"{name}: missing")
        continue
    try:
        json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        bad.append(f"{name}: {exc}")
if bad:
    print("INVALID: " + "; ".join(bad))
else:
    print("OK")
PY
)"
else
  PY_COMPILE="SKIPPED"
  JSON_STATUS="SKIPPED (python3 missing)"
fi

NODE_STATUS="MISSING"
if have node; then NODE_STATUS="$(node --version 2>&1)"; fi
NPX_STATUS="MISSING"
if have npx; then NPX_STATUS="OK"; fi

OPENCODE_STATUS="MISSING"
if have opencode; then
  OPENCODE_STATUS="$(opencode --version 2>&1 || echo OK) ($(command -v opencode))"
elif [ -x "$HOME/.opencode/bin/opencode" ]; then
  OPENCODE_STATUS="$("$HOME/.opencode/bin/opencode" --version 2>&1 || echo OK) ($HOME/.opencode/bin/opencode)"
fi

AGY_STATUS="MISSING"
if have agy; then
  AGY_STATUS="$(agy --version 2>&1 || echo OK) ($(command -v agy))"
elif [ -x "$HOME/.local/bin/agy" ]; then
  AGY_STATUS="$("$HOME/.local/bin/agy" --version 2>&1 || echo OK) ($HOME/.local/bin/agy)"
fi

PW_STATUS="MISSING"
if ls "$HOME/.cache/ms-playwright"/chromium-* >/dev/null 2>&1; then
  PW_STATUS="OK ($(ls -d "$HOME/.cache/ms-playwright"/chromium-* | wc -l) build(s))"
else
  PW_STATUS="MISSING (run: npx -y playwright@latest install chromium)"
fi

PYPdf_STATUS="MISSING (optional)"
if [ "$PY_OK" -eq 1 ] && python3 -c "import pypdf" >/dev/null 2>&1; then
  PYPdf_STATUS="OK"
fi

LATEX_STATUS="MISSING (optional; tailoring still writes .tex + .md mirrors)"
if have lualatex && have xelatex; then LATEX_STATUS="OK"; fi

PDFTOTEXT_STATUS="MISSING (optional)"
if have pdftotext; then PDFTOTEXT_STATUS="OK"; fi

CREDS_STATUS="MISSING"
if [ -f .creds.sh ]; then
  if grep -q "your-16-char-app-password" .creds.sh 2>/dev/null || grep -q "you@gmail.com" .creds.sh 2>/dev/null; then
    CREDS_STATUS="placeholder present ($(stat -c '%a' .creds.sh 2>/dev/null || echo '?')) — edit .creds.sh with real SMTP credentials"
  else
    CREDS_STATUS="present ($(stat -c '%a' .creds.sh 2>/dev/null || echo '?')) — verify with: python3 scripts/notify_email.py --status"
  fi
fi

PROFILE_STATUS="MISSING"
if [ "$PY_OK" -eq 1 ] && [ -f data/profile.json ]; then
  PROFILE_STATUS="$(python3 - <<'PY'
import json, pathlib
p = pathlib.Path("data/profile.json")
try:
    d = json.loads(p.read_text(encoding="utf-8"))
except Exception:
    print("invalid JSON")
    raise SystemExit
name = str(d.get("name", "") or "").strip()
print("configured" if name else "template only — needs profile data")
PY
)"
fi

MCP_STATUS="MISSING"
if [ -f .agents/mcp_config.json ]; then MCP_STATUS="OK (.agents/mcp_config.json)"; fi

info "=============================================="
info " JobApply bootstrap summary"
info "=============================================="
info "Repo:               $ROOT"
info "Python:             $PY_STATUS (syntax check: $PY_COMPILE)"
info "JSON validation:    $JSON_STATUS"
info "Node / npx:         $NODE_STATUS / $NPX_STATUS"
info "OpenCode:           $OPENCODE_STATUS"
info "Antigravity CLI:    $AGY_STATUS"
info "Playwright Chromium:$PW_STATUS"
info "pypdf:              $PYPdf_STATUS"
info "lualatex/xelatex:   $LATEX_STATUS"
info "pdftotext:          $PDFTOTEXT_STATUS"
info "Playwright MCP:     $MCP_STATUS"
info ".creds.sh:          $CREDS_STATUS"
info "data/profile.json:  $PROFILE_STATUS"
info "data/config.json:   $( [ -f data/config.json ] && echo OK || echo MISSING )"
if [ "${CREDS_CREATED:-0}" = "1" ]; then
  info "Note:               created .creds.sh placeholder from .creds.sh.example (chmod 600)"
fi
if [ "${PROFILE_CREATED:-0}" = "1" ]; then
  info "Note:               created data/profile.json from template"
fi
info "=============================================="
info "Next steps:"
info "  1. Fill .creds.sh with SMTP credentials (never commit it; chmod 600)."
info "  2. Ensure data/profile.json is populated from real resume/source documents."
info "  3. Test email preview: python3 scripts/notify_email.py --test --dry-run"
info "  4. Review data/config.json — keep dry_run:true and outreach_dry_run:true initially."
info "  5. Run a cycle in Antigravity/OpenCode with /run-cycle, or schedule daily:"
info "       ./scripts/install_cron.sh 09:00"
info "  6. Re-check anytime with: ./scripts/bootstrap.sh --check"

if [ "$PY_OK" -ne 1 ]; then
  warn "python3 is required. Install Python 3.10+ and re-run."
  exit 1
fi
if [ "$PY_COMPILE" = "FAILED" ] || [ "${JSON_STATUS#INVALID}" != "$JSON_STATUS" ]; then
  exit 1
fi
exit 0
