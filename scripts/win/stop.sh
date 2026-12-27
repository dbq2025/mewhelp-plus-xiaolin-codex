#!/usr/bin/env bash
set -euo pipefail
PROJECT_DIR="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
cd "$PROJECT_DIR"
export PATH="$HOME/.local/bin:$PATH"
export PYTHONUTF8=1
if [ "${1:-}" = "--dry" ]; then
  .venv/bin/python scripts/win/processes.py --dry
  docker compose ps
  exit 0
fi
status=0
.venv/bin/python -B scripts/ch10/service.py stop || status=1
.venv/bin/python scripts/win/processes.py || status=1
if docker info >/dev/null 2>&1; then
  docker compose stop || status=1
else
  echo "Docker unavailable; could not verify container shutdown." >&2
  status=1
fi
if [ "$status" -ne 0 ]; then
  echo "Some services could not be stopped. Check errors above." >&2
  exit 1
fi
echo "Stopped project processes and containers; data volumes retained."
