#!/usr/bin/env bash
# Convenience entry point: ./install.sh  ==  ./scripts/bootstrap.sh --auto-install
# Pass --check to run read-only verification instead.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ "${1:-}" = "--check" ]; then
  exec "$ROOT/scripts/bootstrap.sh" --check
fi
exec "$ROOT/scripts/bootstrap.sh" --auto-install "$@"
