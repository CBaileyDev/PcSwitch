"""PcSwitch — remotely switch on and manage PCs over the network.

PcSwitch is a small, dependency-free toolkit for waking computers with
`Wake-on-LAN <https://en.wikipedia.org/wiki/Wake-on-LAN>`_ magic packets,
keeping a friendly registry of the machines you care about, and checking
whether they are reachable.

It can be used both as a command-line tool::

    pcswitch add gaming-pc --mac 11:22:33:44:55:66
    pcswitch on gaming-pc
    pcswitch status gaming-pc

and as a library::

    from pcswitch import send_magic_packet
    send_magic_packet("11:22:33:44:55:66")

See :mod:`pcswitch.wol` for the low-level packet helpers and
:mod:`pcswitch.hosts` for the host registry.
"""

from __future__ import annotations

from .errors import (
    ConfigError,
    HostExistsError,
    HostNotFoundError,
    InvalidMACError,
    PcSwitchError,
)
from .hosts import Host, HostRegistry
from .wol import (
    DEFAULT_BROADCAST,
    DEFAULT_PORT,
    build_magic_packet,
    mac_to_bytes,
    normalize_mac,
    send_magic_packet,
)

__version__ = "0.1.0"

__all__ = [
    "DEFAULT_BROADCAST",
    "DEFAULT_PORT",
    "ConfigError",
    "Host",
    "HostExistsError",
    "HostNotFoundError",
    "HostRegistry",
    "InvalidMACError",
    "PcSwitchError",
    "__version__",
    "build_magic_packet",
    "mac_to_bytes",
    "normalize_mac",
    "send_magic_packet",
]
