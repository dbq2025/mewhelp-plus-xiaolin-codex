#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$MEWHELP_ROOT"
exec "$MEWHELP_ROOT/.venv/bin/python" "$@"
