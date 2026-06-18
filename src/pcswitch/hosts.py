"""The host registry: a named collection of machines you can wake.

Hosts are stored as JSON so the file stays easy to read, diff and hand-edit::

    {
      "version": 1,
      "hosts": {
        "gaming-pc": {
          "mac": "11:22:33:44:55:66",
          "broadcast": "192.168.1.255",
          "port": 9,
          "description": "Living-room rig"
        }
      }
    }
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .errors import ConfigError, HostExistsError, HostNotFoundError
from .wol import normalize_mac

#: Schema version written to new files. Bumped only on breaking changes.
SCHEMA_VERSION = 1


@dataclass
class Host:
    """A single registered machine.

    Attributes:
        name: Unique, human-friendly identifier used on the command line.
        mac: MAC address, always stored in canonical ``aa:bb:cc:dd:ee:ff`` form.
        broadcast: Optional per-host broadcast address override.
        port: Optional per-host UDP port override.
        secureon: Optional SecureOn password.
        description: Optional free-text note.
    """

    name: str
    mac: str
    broadcast: str | None = None
    port: int | None = None
    secureon: str | None = None
    description: str | None = None

    def __post_init__(self) -> None:
        # Normalize on construction so equality and storage are consistent.
        self.mac = normalize_mac(self.mac)
        if self.secureon is not None:
            self.secureon = normalize_mac(self.secureon)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable mapping (name is the dict key, omitted)."""
        data: dict[str, Any] = {"mac": self.mac}
        if self.broadcast is not None:
            data["broadcast"] = self.broadcast
        if self.port is not None:
            data["port"] = self.port
        if self.secureon is not None:
            data["secureon"] = self.secureon
        if self.description is not None:
            data["description"] = self.description
        return data

    @classmethod
    def from_dict(cls, name: str, data: dict[str, Any]) -> Host:
        """Build a :class:`Host` from its name and stored mapping."""
        if "mac" not in data:
            raise ConfigError(f"host {name!r} is missing a 'mac' field")
        return cls(
            name=name,
            mac=str(data["mac"]),
            broadcast=data.get("broadcast"),
            port=data.get("port"),
            secureon=data.get("secureon"),
            description=data.get("description"),
        )


class HostRegistry:
    """An ordered, name-keyed collection of :class:`Host` objects.

    The registry is decoupled from storage: construct it empty, :meth:`load`
    from a path, mutate it, then :meth:`save`. Iteration yields hosts in
    insertion order.
    """

    def __init__(self, path: Path | None = None) -> None:
        self._hosts: dict[str, Host] = {}
        self.path = path

    # -- container protocol -------------------------------------------------
    def __iter__(self) -> Iterator[Host]:
        return iter(self._hosts.values())

    def __len__(self) -> int:
        return len(self._hosts)

    def __contains__(self, name: object) -> bool:
        return name in self._hosts

    # -- access -------------------------------------------------------------
    def get(self, name: str) -> Host:
        """Return the host named ``name`` or raise :class:`HostNotFoundError`."""
        try:
            return self._hosts[name]
        except KeyError:
            raise HostNotFoundError(f"no host named {name!r}") from None

    def names(self) -> list[str]:
        """Return registered host names in insertion order."""
        return list(self._hosts)

    # -- mutation -----------------------------------------------------------
    def add(self, host: Host, *, overwrite: bool = False) -> None:
        """Add ``host`` to the registry.

        Raises:
            HostExistsError: if a host with the same name exists and
                ``overwrite`` is ``False``.
        """
        if not overwrite and host.name in self._hosts:
            raise HostExistsError(f"host {host.name!r} already exists")
        self._hosts[host.name] = host

    def remove(self, name: str) -> Host:
        """Remove and return the host named ``name``."""
        try:
            return self._hosts.pop(name)
        except KeyError:
            raise HostNotFoundError(f"no host named {name!r}") from None

    # -- persistence --------------------------------------------------------
    def load(self, path: Path | None = None) -> HostRegistry:
        """Load hosts from ``path`` (or :attr:`path`), replacing current state.

        A missing file yields an empty registry — this is not an error, so a
        fresh install "just works". Malformed content raises
        :class:`ConfigError`.
        """
        target = path or self.path
        if target is None:
            raise ValueError("no path given to load() and registry.path is unset")
        self.path = target

        if not target.exists():
            self._hosts = {}
            return self

        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            raise ConfigError(f"could not read config at {target}: {exc}") from exc

        if not isinstance(raw, dict) or not isinstance(raw.get("hosts", {}), dict):
            raise ConfigError(f"malformed config at {target}: expected a hosts object")

        hosts: dict[str, Host] = {}
        for name, data in raw.get("hosts", {}).items():
            if not isinstance(data, dict):
                raise ConfigError(f"malformed entry for host {name!r} in {target}")
            hosts[name] = Host.from_dict(name, data)
        self._hosts = hosts
        return self

    def save(self, path: Path | None = None) -> Path:
        """Write the registry to ``path`` (or :attr:`path`) atomically.

        Parent directories are created as needed. Returns the path written.
        """
        target = path or self.path
        if target is None:
            raise ValueError("no path given to save() and registry.path is unset")

        target.parent.mkdir(parents=True, exist_ok=True)
        document = {
            "version": SCHEMA_VERSION,
            "hosts": {h.name: h.to_dict() for h in self._hosts.values()},
        }
        text = json.dumps(document, indent=2, sort_keys=False) + "\n"

        # Write to a sibling temp file then replace, so a crash mid-write can
        # never corrupt an existing registry.
        tmp = target.with_name(target.name + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(target)
        self.path = target
        return target
