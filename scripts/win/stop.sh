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
.venv/bin/python -B scripts/ch10/service.py stop
.venv/bin/python scripts/win/processes.py
if docker info >/dev/null 2>&1; then
  docker compose stop
fi
echo "Stopped project processes and containers; data volumes retained."
