"""Lightweight reachability checks used by ``pcswitch status``.

Two strategies are offered:

* :func:`ping` — ICMP echo via the system ``ping`` binary. No special
  privileges required, and it answers the real question ("is the machine
  powered on and on the network?").
* :func:`tcp_probe` — a TCP connect to a known open port. Useful when ICMP is
  filtered or you specifically care about a service (RDP on 3389, SSH on 22…).
"""

from __future__ import annotations

import os
import socket
import subprocess


def ping_command(host: str, count: int, timeout: float) -> list[str]:
    """Build the platform-appropriate ``ping`` argument vector.

    Kept separate from :func:`ping` so the command can be unit-tested without
    spawning a process.
    """
    if os.name == "nt":
        # Windows: -n count, -w per-reply timeout in milliseconds.
        return ["ping", "-n", str(count), "-w", str(int(timeout * 1000)), host]
    # Unix-likes (Linux, macOS, BSD): -c count. Per-reply wait flags differ
    # between platforms, so we rely on the subprocess timeout for the overall
    # bound and only pass the portable count flag here.
    return ["ping", "-c", str(count), host]


def ping(host: str, *, count: int = 1, timeout: float = 2.0) -> bool:
    """Return ``True`` if ``host`` answers an ICMP echo within ``timeout``.

    Never raises: a missing ``ping`` binary, a timeout, or any failure simply
    yields ``False``.
    """
    cmd = ping_command(host, count, timeout)
    # Overall wall-clock budget: per-ping timeout times count, plus slack.
    budget = timeout * count + 1.0
    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=budget,
            check=False,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return False
    return result.returncode == 0


def tcp_probe(host: str, port: int, *, timeout: float = 2.0) -> bool:
    """Return ``True`` if a TCP connection to ``host:port`` succeeds.

    Never raises; unresolvable hosts and refused/timed-out connections all
    yield ``False``.
    """
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except (OSError, ValueError):
        return False
