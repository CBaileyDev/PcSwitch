"""Tests for the Wake-on-LAN primitives in :mod:`pcswitch.wol`."""

from __future__ import annotations

import socket
from unittest import mock

import pytest

from pcswitch import wol
from pcswitch.errors import InvalidMACError


@pytest.mark.parametrize(
    "raw",
    [
        "11:22:33:44:55:66",
        "11-22-33-44-55-66",
        "1122.3344.5566",
        "112233445566",
        "11:22:33:44:55:66  ",
        "  11:22:33:44:55:66",
        "AA:BB:CC:DD:EE:FF",
    ],
)
def test_normalize_mac_accepts_common_notations(raw: str) -> None:
    result = wol.normalize_mac(raw)
    assert result.count(":") == 5
    assert result == result.lower()
    assert all(len(part) == 2 for part in result.split(":"))


def test_normalize_mac_is_canonical_lowercase() -> None:
    assert wol.normalize_mac("AA-BB-CC-DD-EE-FF") == "aa:bb:cc:dd:ee:ff"


@pytest.mark.parametrize(
    "bad",
    ["", "11:22:33", "gg:22:33:44:55:66", "11223344556", "1122334455667", "not-a-mac"],
)
def test_normalize_mac_rejects_invalid(bad: str) -> None:
    with pytest.raises(InvalidMACError):
        wol.normalize_mac(bad)


def test_normalize_mac_rejects_non_string() -> None:
    with pytest.raises(InvalidMACError):
        wol.normalize_mac(123456)  # type: ignore[arg-type]


def test_mac_to_bytes() -> None:
    assert wol.mac_to_bytes("11:22:33:44:55:66") == b"\x11\x22\x33\x44\x55\x66"
    assert len(wol.mac_to_bytes("aabbccddeeff")) == 6


def test_build_magic_packet_structure() -> None:
    packet = wol.build_magic_packet("11:22:33:44:55:66")
    assert len(packet) == 102
    assert packet[:6] == b"\xff" * 6
    assert packet[6:12] == b"\x11\x22\x33\x44\x55\x66"
    # The MAC must appear 16 times after the header.
    assert packet[6:] == b"\x11\x22\x33\x44\x55\x66" * 16


def test_build_magic_packet_with_secureon() -> None:
    packet = wol.build_magic_packet("11:22:33:44:55:66", secureon="aabbccddeeff")
    assert len(packet) == 108
    assert packet[-6:] == b"\xaa\xbb\xcc\xdd\xee\xff"


def test_send_magic_packet_uses_broadcast_and_repeats() -> None:
    fake_sock = mock.MagicMock()
    fake_sock.__enter__.return_value = fake_sock

    with mock.patch.object(wol.socket, "socket", return_value=fake_sock) as make_sock:
        packet = wol.send_magic_packet("11:22:33:44:55:66", ip="192.168.1.255", port=7, repeat=3)

    make_sock.assert_called_once_with(socket.AF_INET, socket.SOCK_DGRAM)
    fake_sock.setsockopt.assert_called_once_with(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    assert fake_sock.sendto.call_count == 3
    fake_sock.sendto.assert_called_with(packet, ("192.168.1.255", 7))


def test_send_magic_packet_binds_interface() -> None:
    fake_sock = mock.MagicMock()
    fake_sock.__enter__.return_value = fake_sock
    with mock.patch.object(wol.socket, "socket", return_value=fake_sock):
        wol.send_magic_packet("112233445566", interface="10.0.0.2")
    fake_sock.bind.assert_called_once_with(("10.0.0.2", 0))


def test_send_magic_packet_validates_repeat() -> None:
    with pytest.raises(ValueError, match="repeat"):
        wol.send_magic_packet("112233445566", repeat=0)


def test_send_magic_packet_validates_port() -> None:
    with pytest.raises(ValueError, match="port"):
        wol.send_magic_packet("112233445566", port=70000)
