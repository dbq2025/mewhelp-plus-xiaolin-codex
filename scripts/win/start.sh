#!/usr/bin/env bash
set -euo pipefail
PROJECT_DIR="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
cd "$PROJECT_DIR"
source scripts/ch10/env.sh
export PATH="$HOME/.local/bin:$PATH"
export PYTHONUTF8=1 UV_NO_SYNC=1
BASE_URL=http://127.0.0.1:8000

is_mewhelp() {
  curl --max-time 3 -fsS "$BASE_URL/openapi.json" 2>/dev/null |
    .venv/bin/python -c 'import json,sys; assert json.load(sys.stdin)["info"]["title"] == "MewHelp"' 2>/dev/null
}

if [ "${1:-}" = "--dry" ]; then
  echo "project=$PROJECT_DIR"
  test -f .env && test -x .venv/bin/python
  .venv/bin/python -V
  command -v make
  docker compose config --quiet
  docker info >/dev/null
  echo "Environment checks passed (no services started)"
  exit 0
fi

start_classifier() {
  if [ -f data/ch10/onnx/model.onnx ]; then
    .venv/bin/python -B scripts/ch10/service.py start ||
      echo "WARNING: Classifier unavailable. Chat can still run. See .local-ml/classifier.log" >&2
  fi
}

open_chat() {
  if [ "${MEWHELP_NO_BROWSER:-0}" != "1" ]; then
    explorer.exe "$BASE_URL" >/dev/null 2>&1 || true
  fi
}

if is_mewhelp; then
  if ! .venv/bin/python scripts/win/processes.py --check-app; then
    echo "MewHelp on port 8000 is running from another checkout; stop it before starting this one" >&2
    exit 1
  fi
  start_classifier
  echo "MewHelp already running: $BASE_URL"
  open_chat
  .venv/bin/python scripts/win/processes.py --dry
  exit 0
fi
if curl --max-time 3 -s -o /dev/null "$BASE_URL/"; then
  echo "Port 8000 is occupied by another service" >&2
  exit 1
fi
exec 9>.local-ml/launcher.lock
if ! flock -n 9; then
  echo "MewHelp is already starting. Open $BASE_URL when ready."
  exit 0
fi
start_classifier

if [ "${MEWHELP_NO_BROWSER:-0}" != "1" ]; then
  (
    for _ in $(seq 1 90); do
      if is_mewhelp; then
        open_chat
        exit 0
      fi
      sleep 2
    done
  ) 9>&- &
fi
exec bash scripts/dev.sh
