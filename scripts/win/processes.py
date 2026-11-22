"""Stop only MewHelp processes whose working directory is this checkout."""
import os
from pathlib import Path
import signal
import sys
import time

ROOT = Path(__file__).resolve().parents[2]


def matching_processes(mcp_only=False):
    found = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit() or int(entry.name) == os.getpid():
            continue
        try:
            if (entry / "cwd").resolve() != ROOT:
                continue
            args = (entry / "cmdline").read_bytes().split(b"\0")
            mcp = any(a in (b"mcp_servers/logistics_server.py",
                            b"mcp_servers/aftersales_server.py") for a in args)
            app = b"app.main:app" in args and any(b"uvicorn" in a for a in args)
            if "--check-app" in sys.argv and not app:
                continue
            if mcp or (app and not mcp_only):
                found.append(int(entry.name))
        except (OSError, RuntimeError):
            continue
    return found


if __name__ == "__main__":
    mcp_only = "--mcp-only" in sys.argv
    pids = matching_processes(mcp_only)
    print(f"project={ROOT} pids={pids}", flush=True)
    if "--check-app" in sys.argv:
        sys.exit(0 if pids else 1)
    if "--dry" not in sys.argv:
        for pid in pids:
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        for _ in range(100):
            if not matching_processes(mcp_only):
                break
            time.sleep(0.1)
        else:
            print("Processes did not stop within 10 seconds", file=sys.stderr)
            sys.exit(1)
