#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$MEWHELP_ROOT"
export PATH="$HOME/.local/bin:$PATH"
# Optional, process-local proxy. No Windows proxy/firewall settings are changed.
if [ -n "${WINDOWS_PROXY_PORT:-}" ]; then
  case "$WINDOWS_PROXY_PORT" in *[!0-9]*|'') echo "Invalid proxy port" >&2; exit 1;; esac
  WINDOWS_GATEWAY="$(ip route show default | awk 'NR == 1 { print $3 }')"
  test -n "$WINDOWS_GATEWAY"
  export HTTP_PROXY="http://$WINDOWS_GATEWAY:$WINDOWS_PROXY_PORT"
  export HTTPS_PROXY="$HTTP_PROXY" http_proxy="$HTTP_PROXY" https_proxy="$HTTP_PROXY"
  export NO_PROXY="localhost,127.0.0.1,::1" no_proxy="localhost,127.0.0.1,::1"
fi
if [ ! -x "$MEWHELP_ML_ROOT/venv/bin/python" ]; then
  uv venv --python /usr/bin/python3.12 "$MEWHELP_ML_ROOT/venv"
fi
uv pip install --python "$MEWHELP_ML_ROOT/venv/bin/python" \
  -r scripts/ch10/requirements-ml.lock.txt --index-url https://pypi.org/simple
uv pip check --python "$MEWHELP_ML_ROOT/venv/bin/python"
