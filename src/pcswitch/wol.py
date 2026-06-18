"""Wake-on-LAN primitives: MAC parsing and magic-packet delivery.

A Wake-on-LAN "magic packet" is a UDP datagram whose payload is six ``0xFF``
bytes followed by the target's 6-byte MAC address repeated sixteen times
(102 bytes total). An optional 6-byte *SecureOn* password may be appended,
giving a 108-byte payload, for NICs that require it.

The functions here have no third-party dependencies and never touch the
network unless you call :func:`send_magic_packet`.
"""

from __future__ import annotations

import socket

from .errors import InvalidMACError

#: Default broadcast address. ``255.255.255.255`` reaches every host on the
#: local link; for routed/VLAN setups use the subnet's directed broadcast
#: address (for example ``192.168.1.255``).
DEFAULT_BROADCAST = "255.255.255.255"

#: Default UDP port. Wake-on-LAN is portless at the hardware level, but ports
#: 9 (discard) and 7 (echo) are the conventional choices; 9 is the default.
DEFAULT_PORT = 9

_MAC_SEPARATORS = str.maketrans("", "", ":-. \t")


def normalize_mac(mac: str) -> str:
    """Return ``mac`` in canonical lowercase ``aa:bb:cc:dd:ee:ff`` form.

    Accepts the common notations interchangeably: colon-separated
    (``AA:BB:CC:DD:EE:FF``), hyphen-separated (``AA-BB-CC-DD-EE-FF``),
    Cisco dotted (``aabb.ccdd.eeff``) and bare (``aabbccddeeff``). Casing and
    surrounding whitespace are ignored.

    Raises:
        InvalidMACError: if the value does not contain exactly 12 hex digits.
    """
    if not isinstance(mac, str):  # defensive: clearer error than .translate
        raise InvalidMACError(f"MAC address must be a string, got {type(mac).__name__}")

    cleaned = mac.strip().translate(_MAC_SEPARATORS).lower()
    if len(cleaned) != 12 or any(c not in "0123456789abcdef" for c in cleaned):
        raise InvalidMACError(
            f"{mac!r} is not a valid MAC address (expected 6 hex octets, e.g. 11:22:33:44:55:66)"
        )
    return ":".join(cleaned[i : i + 2] for i in range(0, 12, 2))


def mac_to_bytes(mac: str) -> bytes:
    """Return the 6 raw bytes of ``mac`` (any accepted notation)."""
    return bytes.fromhex(normalize_mac(mac).replace(":", ""))


def build_magic_packet(mac: str, secureon: str | None = None) -> bytes:
    """Build the Wake-on-LAN magic packet for ``mac``.

    Args:
        mac: Target MAC address in any accepted notation.
        secureon: Optional SecureOn password as a 6-octet hex string
            (same notations as a MAC). When given, it is appended to the
            packet, producing a 108-byte payload.

    Returns:
        The raw packet bytes (102 bytes, or 108 with a SecureOn password).
    """
    payload = b"\xff" * 6 + mac_to_bytes(mac) * 16
    if secureon is not None:
        payload += mac_to_bytes(secureon)
    return payload


def send_magic_packet(
    mac: str,
    *,
    ip: str = DEFAULT_BROADCAST,
    port: int = DEFAULT_PORT,
    repeat: int = 1,
    interface: str | None = None,
    secureon: str | None = None,
) -> bytes:
    """Broadcast a Wake-on-LAN magic packet for ``mac``.

    Args:
        mac: Target MAC address in any accepted notation.
        ip: Destination (broadcast) address.
        port: Destination UDP port (typically 9 or 7).
        repeat: How many copies to send. Sending a few copies improves
            reliability on lossy networks. Must be at least 1.
        interface: Optional local IP address to send from. Useful on hosts
            with several NICs to pick the one on the target's subnet.
        secureon: Optional SecureOn password (see :func:`build_magic_packet`).

    Returns:
        The packet that was sent (handy for logging or tests).

    Raises:
        InvalidMACError: if ``mac`` is malformed.
        ValueError: if ``repeat`` or ``port`` are out of range.
        OSError: if the datagram cannot be sent.
    """
    if repeat < 1:
        raise ValueError(f"repeat must be >= 1, got {repeat}")
    if not 0 < port < 65536:
        raise ValueError(f"port must be between 1 and 65535, got {port}")

    packet = build_magic_packet(mac, secureon=secureon)

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        if interface:
            sock.bind((interface, 0))
        for _ in range(repeat):
            sock.sendto(packet, (ip, port))

    return packet
