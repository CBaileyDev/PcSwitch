"""Tests for the host registry in :mod:`pcswitch.hosts`."""

from __future__ import annotations

from pathlib import Path

import pytest

from pcswitch.errors import ConfigError, HostExistsError, HostNotFoundError, InvalidMACError
from pcswitch.hosts import Host, HostRegistry


def test_host_normalizes_mac_on_construction() -> None:
    host = Host(name="pc", mac="AA-BB-CC-DD-EE-FF")
    assert host.mac == "aa:bb:cc:dd:ee:ff"


def test_host_rejects_bad_mac() -> None:
    with pytest.raises(InvalidMACError):
        Host(name="pc", mac="nope")


def test_host_dict_round_trip() -> None:
    host = Host(
        name="pc",
        mac="11:22:33:44:55:66",
        broadcast="192.168.1.255",
        port=7,
        description="desk",
    )
    restored = Host.from_dict("pc", host.to_dict())
    assert restored == host


def test_host_to_dict_omits_unset_optionals() -> None:
    data = Host(name="pc", mac="112233445566").to_dict()
    assert data == {"mac": "11:22:33:44:55:66"}


def test_from_dict_requires_mac() -> None:
    with pytest.raises(ConfigError):
        Host.from_dict("pc", {"port": 9})


def test_registry_add_get_remove() -> None:
    reg = HostRegistry()
    reg.add(Host(name="pc", mac="112233445566"))
    assert "pc" in reg
    assert len(reg) == 1
    assert reg.get("pc").mac == "11:22:33:44:55:66"
    assert reg.names() == ["pc"]

    removed = reg.remove("pc")
    assert removed.name == "pc"
    assert "pc" not in reg
    assert len(reg) == 0


def test_registry_rejects_duplicate() -> None:
    reg = HostRegistry()
    reg.add(Host(name="pc", mac="112233445566"))
    with pytest.raises(HostExistsError):
        reg.add(Host(name="pc", mac="aabbccddeeff"))


def test_registry_overwrite_allowed_with_flag() -> None:
    reg = HostRegistry()
    reg.add(Host(name="pc", mac="112233445566"))
    reg.add(Host(name="pc", mac="aabbccddeeff"), overwrite=True)
    assert reg.get("pc").mac == "aa:bb:cc:dd:ee:ff"


def test_registry_missing_raises() -> None:
    reg = HostRegistry()
    with pytest.raises(HostNotFoundError):
        reg.get("ghost")
    with pytest.raises(HostNotFoundError):
        reg.remove("ghost")


def test_registry_save_and_load(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "hosts.json"
    reg = HostRegistry(path)
    reg.add(Host(name="a", mac="112233445566", description="first"))
    reg.add(Host(name="b", mac="aabbccddeeff", port=7))
    reg.save()

    assert path.exists()

    reloaded = HostRegistry(path)
    reloaded.load()
    assert reloaded.names() == ["a", "b"]
    assert reloaded.get("b").port == 7
    assert reloaded.get("a").description == "first"


def test_load_missing_file_is_empty(tmp_path: Path) -> None:
    reg = HostRegistry(tmp_path / "absent.json")
    reg.load()
    assert len(reg) == 0


def test_load_malformed_json_raises(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text("{not valid json", encoding="utf-8")
    reg = HostRegistry(path)
    with pytest.raises(ConfigError):
        reg.load()


def test_load_wrong_shape_raises(tmp_path: Path) -> None:
    path = tmp_path / "shape.json"
    path.write_text('{"hosts": [1, 2, 3]}', encoding="utf-8")
    reg = HostRegistry(path)
    with pytest.raises(ConfigError):
        reg.load()


def test_save_is_atomic_no_leftover_temp(tmp_path: Path) -> None:
    path = tmp_path / "hosts.json"
    reg = HostRegistry(path)
    reg.add(Host(name="a", mac="112233445566"))
    reg.save()
    assert not (tmp_path / "hosts.json.tmp").exists()


def test_load_without_path_raises() -> None:
    with pytest.raises(ValueError):
        HostRegistry().load()
