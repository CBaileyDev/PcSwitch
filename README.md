# PcSwitch

> Remotely switch on and manage your PCs with Wake-on-LAN — a friendly CLI and a tiny Python library, with **zero runtime dependencies**.

PcSwitch sends [Wake-on-LAN](https://en.wikipedia.org/wiki/Wake-on-LAN) "magic
packets" to power on machines over your network, keeps a named registry of the
computers you care about, and tells you whether they're reachable. Wake your
gaming rig, home server, or office workstation by name:

```console
$ pcswitch add gaming-pc --mac 11:22:33:44:55:66 --broadcast 192.168.1.255
Added host 'gaming-pc' (11:22:33:44:55:66)

$ pcswitch on gaming-pc
✓ Sent magic packet to gaming-pc (11:22:33:44:55:66) via 192.168.1.255:9 x3

$ pcswitch status gaming-pc
● up    gaming-pc
```

---

## Features

- **Wake by name or MAC** — `pcswitch on gaming-pc` or `pcswitch on 11:22:33:44:55:66`.
- **Forgiving MAC parsing** — accepts `11:22:33:44:55:66`, `11-22-33-44-55-66`, Cisco `1122.3344.5566`, or bare `112233445566`, any case.
- **A simple host registry** — stored as readable, hand-editable JSON.
- **Reachability checks** — `pcswitch status` via ICMP ping or a TCP port probe.
- **SecureOn passwords**, custom broadcast addresses, ports, repeat counts, and multi-NIC interface selection.
- **Scripting friendly** — `--json` output and meaningful exit codes.
- **Zero runtime dependencies** — pure Python standard library; nothing extra to install or trust.
- **Typed and tested** — full type hints (`py.typed`), `mypy --strict` clean, and a comprehensive test suite.

## Requirements

- Python **3.9+** (Linux, macOS, or Windows).
- The target machine must have **Wake-on-LAN enabled** — see [Enabling Wake-on-LAN](#enabling-wake-on-lan-on-the-target).
- The sending machine should be on the **same LAN/broadcast domain** as the target (WoL is a layer-2 broadcast and does not normally cross routers).

## Installation

```console
# From a checkout of this repository
pip install .

# Or for development (editable install + dev tools)
pip install -e ".[dev]"
```

This installs the `pcswitch` command. You can also run it without installing the
script via `python -m pcswitch`.

## Quick start

```console
# 1. Register a machine (broadcast/port are optional; sensible defaults apply)
pcswitch add gaming-pc --mac 11:22:33:44:55:66 --broadcast 192.168.1.255 \
    --description "Living-room rig"

# 2. Wake it
pcswitch on gaming-pc

# 3. See everything you've registered, with live status
pcswitch list --status

# 4. Check whether one machine is up
pcswitch status gaming-pc
```

## Command reference

| Command | Aliases | Description |
| --- | --- | --- |
| `pcswitch wake <target>` | `on` | Send a magic packet to a registered host **or** a raw MAC address. |
| `pcswitch add <name> --mac <MAC>` | | Register (or, with `--force`, update) a host. |
| `pcswitch remove <name>` | `rm` | Delete a registered host. |
| `pcswitch list` | `ls` | List registered hosts (`--status` to probe, `--json` for machine output). |
| `pcswitch show <name>` | | Show one host's full details. |
| `pcswitch status [name]` | | Probe one host, or all of them, for reachability. |

Global options: `-c/--config PATH` (registry location), `-v/--verbose`,
`--version`, and `-h/--help` on every command.

### `wake` / `on`

```console
pcswitch on gaming-pc                 # wake a registered host
pcswitch on 11:22:33:44:55:66         # wake a raw MAC address
pcswitch wake gaming-pc -n 5          # send 5 packets for reliability
pcswitch wake gaming-pc -b 10.0.0.255 -p 7   # override broadcast and port
pcswitch wake --mac 11:22:33:44:55:66 --interface 192.168.1.10   # pick a NIC
```

`wake` resolves `target` against the registry first; if it isn't a known name,
it's treated as a MAC address. Pass `--mac` to force MAC interpretation.

### `status`

```console
pcswitch status                # ping every registered host
pcswitch status gaming-pc      # ping one host (or any hostname/IP)
pcswitch status nas --tcp 22   # probe a TCP port instead of pinging
```

Exits non-zero if any probed host is down, so it slots neatly into scripts:

```console
if pcswitch status gaming-pc; then echo "ready"; fi
```

## Configuration

Hosts live in a small JSON file. The location is resolved in this order:

1. `--config PATH` on the command line.
2. The `PCSWITCH_CONFIG` environment variable.
3. `$XDG_CONFIG_HOME/pcswitch/hosts.json`.
4. `%APPDATA%\pcswitch\hosts.json` (Windows).
5. `~/.config/pcswitch/hosts.json` (default fallback).

The file is plain JSON and safe to edit by hand or commit to a dotfiles repo:

```json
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
```

Writes are atomic (temp file + rename), so an interrupted save can't corrupt an
existing registry.

## Library usage

PcSwitch is also a small importable library:

```python
from pcswitch import send_magic_packet, build_magic_packet, normalize_mac

# Normalize any MAC notation to canonical form
normalize_mac("AABB.CCDD.EEFF")          # -> "aa:bb:cc:dd:ee:ff"

# Build a packet without sending it (e.g. to log or inspect)
packet = build_magic_packet("11:22:33:44:55:66")   # 102 bytes

# Wake a machine
send_magic_packet("11:22:33:44:55:66", ip="192.168.1.255", port=9, repeat=3)
```

The host registry is available too:

```python
from pathlib import Path
from pcswitch import Host, HostRegistry

registry = HostRegistry(Path("hosts.json"))
registry.load()
registry.add(Host(name="nas", mac="aabbccddeeff", port=7))
registry.save()
```

## Enabling Wake-on-LAN on the target

Waking only works if the target machine is configured for it:

1. **BIOS/UEFI** — enable "Wake on LAN", "Power on by PCI-E", or similar.
2. **Operating system / NIC driver** — enable "Wake on Magic Packet" in the
   network adapter's power-management settings. On Linux, check with
   `ethtool <iface>` and enable with `ethtool -s <iface> wol g`.
3. **Wired Ethernet** is the most reliable; Wi-Fi WoL ("WoWLAN") support varies
   by adapter and is often disabled by deep sleep states.
4. WoL is a **local-network broadcast**. To wake a machine across the internet
   you need extra plumbing (a VPN, or a router that forwards a directed
   broadcast / holds a static ARP entry).

## Troubleshooting

- **Nothing happens:** confirm WoL is enabled in both BIOS and the OS, and that
  the MAC address is correct. Try `--broadcast <subnet-broadcast>` (e.g.
  `192.168.1.255`) instead of the default `255.255.255.255`.
- **Multiple network adapters:** use `--interface <local-ip>` to send from the
  NIC on the target's subnet.
- **`status` says "down" but the machine is on:** ICMP may be firewalled. Try a
  TCP probe against a known-open port: `pcswitch status host --tcp 22`.
- **Across VLANs/subnets:** send to that subnet's *directed broadcast* address
  and ensure your switch/router permits it.

## Development

```console
pip install -e ".[dev]"

pytest            # run the test suite
ruff check .      # lint
ruff format .     # format
mypy              # type-check (strict)
```

Continuous integration runs the same checks across Python 3.9–3.13 (see
[`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

The codebase is small and layered:

| Module | Responsibility |
| --- | --- |
| `pcswitch.wol` | MAC parsing and magic-packet construction/sending. |
| `pcswitch.hosts` | `Host` model and the JSON-backed `HostRegistry`. |
| `pcswitch.net` | Reachability probes (ICMP ping, TCP connect). |
| `pcswitch.config` | Config-path resolution. |
| `pcswitch.cli` | Argument parsing and command dispatch. |
| `pcswitch.errors` | Exception hierarchy. |

## Contributing

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE) © CBaileyDev
