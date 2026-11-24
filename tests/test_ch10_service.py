import socket

import pytest

from scripts.ch10 import service


def setup_paths(monkeypatch, tmp_path):
    monkeypatch.setattr(service, "PID", tmp_path / "classifier.pid")
    monkeypatch.setattr(service, "LOG", tmp_path / "classifier.log")


def test_stop_stale_pid_does_not_kill_another_process(monkeypatch, tmp_path):
    setup_paths(monkeypatch, tmp_path)
    service.PID.write_text("12345")
    monkeypatch.setattr(service, "owns", lambda pid: False)
    monkeypatch.setattr(service.os, "kill", lambda *a: pytest.fail("must not kill stale pid"))
    service.main("stop")
    assert not service.PID.exists()


def test_repeated_start_does_not_spawn(monkeypatch, tmp_path):
    setup_paths(monkeypatch, tmp_path)
    service.PID.write_text("12345")
    monkeypatch.setattr(service, "owns", lambda pid: True)
    monkeypatch.setattr(service, "healthy", lambda: True)
    monkeypatch.setattr(service.subprocess, "Popen", lambda *a, **k: pytest.fail("duplicate start"))
    service.main("start")


def test_occupied_port_rejected(monkeypatch, tmp_path):
    setup_paths(monkeypatch, tmp_path)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        real_socket = socket.socket

        class Probe:
            def __enter__(self):
                self.sock = real_socket()
                return self

            def __exit__(self, *args):
                self.sock.close()

            def connect_ex(self, address):
                return self.sock.connect_ex(("127.0.0.1", port))

        monkeypatch.setattr(socket, "socket", Probe)
        with pytest.raises(RuntimeError, match="occupied"):
            service.main("start")


def test_unhealthy_existing_process_is_failure(monkeypatch, tmp_path):
    setup_paths(monkeypatch, tmp_path)
    service.PID.write_text("12345")
    monkeypatch.setattr(service, "owns", lambda pid: True)
    monkeypatch.setattr(service, "healthy", lambda: False)
    with pytest.raises(RuntimeError, match="unhealthy"):
        service.main("start")
