"""Manage the classifier belonging to this checkout, without broad pkill."""
import fcntl
import json
import hashlib
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
PID = ROOT / "data/classifier.pid"
LOG = ROOT / ".local-ml/classifier.log"


def owns(pid):
    try:
        proc = Path(f"/proc/{pid}")
        args = (proc / "cmdline").read_bytes().split(b"\0")
        return (proc / "cwd").resolve() == ROOT and b"scripts/ch10/serve.py" in args
    except OSError:
        return False


def healthy():
    try:
        with urllib.request.urlopen("http://127.0.0.1:8110/healthz", timeout=1) as response:
            body = json.load(response)
        with (ROOT / "data/ch10/onnx/model.onnx").open("rb") as model:
            digest = hashlib.file_digest(model, "sha256").hexdigest()
        return body.get("ok") is True and body.get("model_sha256") == digest
    except (OSError, ValueError):
        return False


def project_pid():
    try:
        pid = int(PID.read_text())
        if owns(pid):
            return pid
    except (OSError, ValueError):
        pass
    # A previous launcher may have lost or overwritten the pid file.
    matches = [int(p.name) for p in Path("/proc").iterdir()
               if p.name.isdigit() and owns(int(p.name))]
    if len(matches) > 1:
        raise RuntimeError("Multiple project classifiers found; check .local-ml/classifier.log")
    if matches:
        PID.write_text(str(matches[0]))
        print(f"Recovered project classifier pid={matches[0]}", flush=True)
        return matches[0]
    return None


def main(action):
    pid = project_pid()
    if action == "stop":
        if pid and owns(pid):
            os.kill(pid, signal.SIGTERM)
            for _ in range(100):
                if not owns(pid):
                    break
                time.sleep(0.1)
            else:
                raise RuntimeError("Classifier did not stop within 10 seconds")
        PID.unlink(missing_ok=True)
        print("Classifier stopped")
        return
    if action != "start":
        raise ValueError("Expected start or stop")
    if pid and owns(pid):
        if not healthy():
            raise RuntimeError("Project classifier exists but is unhealthy; inspect log before restarting")
        print("Project classifier already running")
        return
    # Reject an occupied port even if another service's health endpoint returns ok.
    import socket
    with socket.socket() as sock:
        if sock.connect_ex(("127.0.0.1", 8110)) == 0:
            raise RuntimeError("Port 8110 is occupied by an unmanaged process")
    PID.parent.mkdir(exist_ok=True)
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("ab") as output:
        proc = subprocess.Popen(["bash", "scripts/ch10/run_ml.sh", "scripts/ch10/serve.py"],
                                cwd=ROOT, stdout=output, stderr=subprocess.STDOUT,
                                start_new_session=True)
    PID.write_text(str(proc.pid))
    for _ in range(120):
        if proc.poll() is not None:
            PID.unlink(missing_ok=True)
            raise RuntimeError(f"Classifier exited {proc.returncode}; inspect {LOG}")
        if owns(proc.pid) and healthy():
            print(f"Classifier ready on 8110, pid={proc.pid}")
            return
        time.sleep(0.5)
    # This process was created here, so termination cannot affect another checkout.
    proc.terminate()
    proc.wait(timeout=10)
    PID.unlink(missing_ok=True)
    raise RuntimeError(f"Classifier startup timed out; inspect {LOG}")


if __name__ == "__main__":
    LOG.parent.mkdir(exist_ok=True)
    with (LOG.parent / "classifier.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        main(sys.argv[1])
