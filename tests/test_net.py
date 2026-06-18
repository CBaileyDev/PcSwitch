"""Tests for reachability helpers in :mod:`pcswitch.net`."""

from __future__ import annotations

import socket
import subprocess
from unittest import mock

import pytest

from pcswitch import net


def test_ping_command_posix(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(net.os, "name", "posix")
    assert net.ping_command("host", 2, 1.5) == ["ping", "-c", "2", "host"]


def test_ping_command_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(net.os, "name", "nt")
    assert net.ping_command("host", 1, 2.0) == ["ping", "-n", "1", "-w", "2000", "host"]


def test_ping_success() -> None:
    completed = subprocess.CompletedProcess(args=["ping"], returncode=0)
    with mock.patch.object(net.subprocess, "run", return_value=completed):
        assert net.ping("example.com") is True


def test_ping_failure_returncode() -> None:
    completed = subprocess.CompletedProcess(args=["ping"], returncode=1)
    with mock.patch.object(net.subprocess, "run", return_value=completed):
        assert net.ping("example.com") is False


def test_ping_missing_binary() -> None:
    with mock.patch.object(net.subprocess, "run", side_effect=FileNotFoundError):
        assert net.ping("example.com") is False


def test_ping_timeout() -> None:
    err = subprocess.TimeoutExpired(cmd="ping", timeout=1)
    with mock.patch.object(net.subprocess, "run", side_effect=err):
        assert net.ping("example.com") is False


def test_tcp_probe_open_port() -> None:
    # Bind a real listener on an ephemeral port and probe it.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        port = server.getsockname()[1]
        assert net.tcp_probe("127.0.0.1", port, timeout=1.0) is True


def test_tcp_probe_closed_port() -> None:
    # Find a port that is almost certainly closed by binding then releasing it.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as tmp:
        tmp.bind(("127.0.0.1", 0))
        port = tmp.getsockname()[1]
    assert net.tcp_probe("127.0.0.1", port, timeout=0.5) is False
