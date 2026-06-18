"""Exception types raised across PcSwitch.

All exceptions inherit from :class:`PcSwitchError`, so callers can catch the
whole family with a single ``except PcSwitchError``. Where it is natural, the
errors also inherit from a matching built-in (``ValueError``, ``KeyError``)
so existing ``except`` clauses keep working.
"""

from __future__ import annotations


class PcSwitchError(Exception):
    """Base class for every error raised by PcSwitch."""


class InvalidMACError(PcSwitchError, ValueError):
    """Raised when a string cannot be parsed as a 6-octet MAC address."""


class HostNotFoundError(PcSwitchError, KeyError):
    """Raised when a host name is not present in the registry."""

    def __str__(self) -> str:  # pragma: no cover - trivial
        # KeyError.__str__ adds surrounding quotes; keep our message clean.
        return self.args[0] if self.args else ""


class HostExistsError(PcSwitchError):
    """Raised when adding a host whose name is already registered."""


class ConfigError(PcSwitchError):
    """Raised when the on-disk configuration cannot be read or parsed."""
