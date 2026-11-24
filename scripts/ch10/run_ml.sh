#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$MEWHELP_ROOT"
PYTHON="$MEWHELP_ML_ROOT/venv/bin/python"
if [ ! -x "$PYTHON" ]; then
  echo "Missing project ML environment: $PYTHON" >&2
  exit 1
fi
exec "$PYTHON" "$@"
