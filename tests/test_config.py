"""Tests for config path resolution in :mod:`pcswitch.config`."""

from __future__ import annotations

from pathlib import Path

import pytest

from pcswitch import config


def test_env_override_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(config.ENV_VAR, "/tmp/custom/hosts.json")
    monkeypatch.setenv("XDG_CONFIG_HOME", "/should/be/ignored")
    assert config.default_config_path() == Path("/tmp/custom/hosts.json")


def test_xdg_config_home(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(config.ENV_VAR, raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", "/xdg")
    assert config.default_config_path() == Path("/xdg/pcswitch/hosts.json")


def test_default_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(config.ENV_VAR, raising=False)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setattr(config.os, "name", "posix")
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: Path("/home/tester")))
    assert config.default_config_path() == Path("/home/tester/.config/pcswitch/hosts.json")
