"""End-to-end tests for the command-line interface in :mod:`pcswitch.cli`."""

from __future__ import annotations

import json
import socket
from pathlib import Path
from unittest import mock

import pytest

from pcswitch import cli


@pytest.fixture
def cfg(tmp_path: Path) -> str:
    """Return a path to an isolated (non-existent) registry file."""
    return str(tmp_path / "hosts.json")


def run(cfg: str, *args: str) -> int:
    return cli.main(["--config", cfg, *args])


def test_version_flag(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert "pcswitch" in capsys.readouterr().out


def test_no_command_is_usage_error() -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main([])
    assert exc.value.code == cli.EXIT_USAGE


def test_add_list_show_remove_round_trip(cfg: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(cfg, "add", "pc", "--mac", "11:22:33:44:55:66", "-d", "desk rig") == 0
    capsys.readouterr()

    assert run(cfg, "list") == 0
    out = capsys.readouterr().out
    assert "pc" in out
    assert "11:22:33:44:55:66" in out
    assert "desk rig" in out

    assert run(cfg, "show", "pc") == 0
    out = capsys.readouterr().out
    assert "11:22:33:44:55:66" in out

    assert run(cfg, "remove", "pc") == 0
    capsys.readouterr()

    assert run(cfg, "list") == 0
    assert "No hosts registered" in capsys.readouterr().out


def test_add_duplicate_fails(cfg: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(cfg, "add", "pc", "--mac", "112233445566") == 0
    capsys.readouterr()
    assert run(cfg, "add", "pc", "--mac", "aabbccddeeff") == cli.EXIT_ERROR
    assert "already exists" in capsys.readouterr().err


def test_add_force_overwrites(cfg: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(cfg, "add", "pc", "--mac", "112233445566") == 0
    assert run(cfg, "add", "pc", "--mac", "aabbccddeeff", "--force") == 0
    capsys.readouterr()
    assert run(cfg, "show", "pc", "--json") == 0
    data = json.loads(capsys.readouterr().out)
    assert data["mac"] == "aa:bb:cc:dd:ee:ff"


def test_remove_missing_fails(cfg: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(cfg, "remove", "ghost") == cli.EXIT_ERROR
    assert "no host named" in capsys.readouterr().err


def test_show_missing_fails(cfg: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(cfg, "show", "ghost") == cli.EXIT_ERROR


def test_wake_by_mac(cfg: str, capsys: pytest.CaptureFixture[str]) -> None:
    with mock.patch.object(cli, "send_magic_packet") as send:
        assert run(cfg, "wake", "11:22:33:44:55:66", "-n", "1") == 0
    send.assert_called_once()
    args, kwargs = send.call_args
    assert args[0] == "11:22:33:44:55:66"
    assert kwargs["repeat"] == 1
    assert "Sent magic packet" in capsys.readouterr().out


def test_wake_resolves_host_settings(cfg: str) -> None:
    run(cfg, "add", "pc", "--mac", "aabbccddeeff", "-b", "192.168.0.255", "-p", "7")
    with mock.patch.object(cli, "send_magic_packet") as send:
        assert run(cfg, "wake", "pc") == 0
    _, kwargs = send.call_args
    assert send.call_args[0][0] == "aa:bb:cc:dd:ee:ff"
    assert kwargs["ip"] == "192.168.0.255"
    assert kwargs["port"] == 7


def test_wake_on_alias(cfg: str) -> None:
    with mock.patch.object(cli, "send_magic_packet") as send:
        assert run(cfg, "on", "112233445566") == 0
    send.assert_called_once()


def test_wake_unknown_target_fails(cfg: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(cfg, "wake", "not-a-host") == cli.EXIT_ERROR
    assert "not a valid MAC" in capsys.readouterr().err


def test_wake_flag_overrides_host(cfg: str) -> None:
    run(cfg, "add", "pc", "--mac", "aabbccddeeff", "-p", "7")
    with mock.patch.object(cli, "send_magic_packet") as send:
        assert run(cfg, "wake", "pc", "-p", "9", "-b", "10.0.0.255") == 0
    _, kwargs = send.call_args
    assert kwargs["port"] == 9
    assert kwargs["ip"] == "10.0.0.255"


def test_list_json(cfg: str, capsys: pytest.CaptureFixture[str]) -> None:
    run(cfg, "add", "pc", "--mac", "112233445566")
    capsys.readouterr()
    assert run(cfg, "list", "--json") == 0
    data = json.loads(capsys.readouterr().out)
    assert data[0]["name"] == "pc"
    assert data[0]["mac"] == "11:22:33:44:55:66"


def test_status_tcp_up(cfg: str, capsys: pytest.CaptureFixture[str]) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        port = server.getsockname()[1]
        assert run(cfg, "status", "127.0.0.1", "--tcp", str(port)) == cli.EXIT_OK
    assert "up" in capsys.readouterr().out


def test_status_all_empty(cfg: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(cfg, "status") == cli.EXIT_OK
    assert "No hosts registered" in capsys.readouterr().out


def test_status_down_returns_error(cfg: str) -> None:
    with mock.patch.object(cli, "ping", return_value=False):
        run(cfg, "add", "pc", "--mac", "112233445566")
        assert run(cfg, "status") == cli.EXIT_ERROR


def test_no_color_env_disables_color(
    cfg: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("NO_COLOR", "1")
    run(cfg, "add", "pc", "--mac", "112233445566")
    capsys.readouterr()
    run(cfg, "list")
    assert "\033[" not in capsys.readouterr().out
