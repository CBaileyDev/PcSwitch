"""Command-line interface for PcSwitch.

Run ``pcswitch --help`` (or ``python -m pcswitch --help``) for usage. The
:func:`main` entry point returns a process exit code and never raises for
expected error conditions, so it is safe to call from tests.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence

from . import __version__
from .config import default_config_path
from .errors import InvalidMACError, PcSwitchError
from .hosts import Host, HostRegistry
from .net import ping, tcp_probe
from .wol import DEFAULT_BROADCAST, DEFAULT_PORT, normalize_mac, send_magic_packet

PROG = "pcswitch"

# Exit codes.
EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2


# --------------------------------------------------------------------------- #
# Output helpers
# --------------------------------------------------------------------------- #
def _use_color(stream: object) -> bool:
    """Decide whether to emit ANSI color on ``stream``.

    Honors the ``NO_COLOR`` convention (https://no-color.org) and only colors
    real terminals.
    """
    if os.environ.get("NO_COLOR") is not None:
        return False
    if os.environ.get("PCSWITCH_FORCE_COLOR"):
        return True
    return bool(getattr(stream, "isatty", lambda: False)())


def _paint(text: str, code: str, stream: object) -> str:
    if not _use_color(stream):
        return text
    return f"\033[{code}m{text}\033[0m"


def _err(message: str) -> None:
    prefix = _paint("error:", "31;1", sys.stderr)
    print(f"{PROG}: {prefix} {message}", file=sys.stderr)


def _info(message: str) -> None:
    print(message)


# --------------------------------------------------------------------------- #
# Argument parsing
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    """Construct the top-level argument parser and all subcommands."""
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="Remotely switch on and manage PCs with Wake-on-LAN.",
        epilog="Run 'pcswitch <command> --help' for command-specific options.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "-c",
        "--config",
        metavar="PATH",
        help=f"path to the host registry (default: {default_config_path()})",
        default=None,
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="print extra detail about what is happening",
    )

    sub = parser.add_subparsers(dest="command", metavar="<command>")
    sub.required = True

    # wake / on -------------------------------------------------------------
    p_wake = sub.add_parser(
        "wake",
        aliases=["on"],
        help="send a Wake-on-LAN packet to a host or MAC address",
        description="Send a Wake-on-LAN magic packet to wake a machine.",
    )
    p_wake.add_argument(
        "target",
        help="a registered host name, or a MAC address (e.g. 11:22:33:44:55:66)",
    )
    p_wake.add_argument(
        "--mac",
        action="store_true",
        help="force TARGET to be interpreted as a MAC address, not a host name",
    )
    p_wake.add_argument(
        "-b",
        "--broadcast",
        metavar="IP",
        help=f"broadcast address to send to (default: {DEFAULT_BROADCAST})",
    )
    p_wake.add_argument(
        "-p",
        "--port",
        type=int,
        metavar="PORT",
        help=f"UDP port to send to (default: {DEFAULT_PORT})",
    )
    p_wake.add_argument(
        "-n",
        "--repeat",
        type=int,
        default=3,
        metavar="N",
        help="number of packets to send for reliability (default: %(default)s)",
    )
    p_wake.add_argument(
        "--interface",
        metavar="IP",
        help="local IP address to send from (for multi-NIC hosts)",
    )
    p_wake.add_argument(
        "--secureon",
        metavar="PASSWORD",
        help="SecureOn password as a 6-octet hex string",
    )
    p_wake.set_defaults(func=cmd_wake)

    # add -------------------------------------------------------------------
    p_add = sub.add_parser(
        "add",
        help="add or update a host in the registry",
        description="Register a host so you can wake it by name.",
    )
    p_add.add_argument("name", help="unique name for the host")
    p_add.add_argument("--mac", required=True, help="the host's MAC address")
    p_add.add_argument("-b", "--broadcast", metavar="IP", help="per-host broadcast address")
    p_add.add_argument("-p", "--port", type=int, metavar="PORT", help="per-host UDP port")
    p_add.add_argument("--secureon", metavar="PASSWORD", help="per-host SecureOn password")
    p_add.add_argument("-d", "--description", help="free-text note about the host")
    p_add.add_argument(
        "-f",
        "--force",
        action="store_true",
        help="overwrite an existing host with the same name",
    )
    p_add.set_defaults(func=cmd_add)

    # remove / rm -----------------------------------------------------------
    p_rm = sub.add_parser(
        "remove",
        aliases=["rm"],
        help="remove a host from the registry",
        description="Delete a registered host.",
    )
    p_rm.add_argument("name", help="name of the host to remove")
    p_rm.set_defaults(func=cmd_remove)

    # list / ls -------------------------------------------------------------
    p_list = sub.add_parser(
        "list",
        aliases=["ls"],
        help="list registered hosts",
        description="Show every registered host.",
    )
    p_list.add_argument(
        "-s",
        "--status",
        action="store_true",
        help="also probe whether each host is online",
    )
    p_list.add_argument("--json", action="store_true", help="output machine-readable JSON")
    p_list.set_defaults(func=cmd_list)

    # show ------------------------------------------------------------------
    p_show = sub.add_parser(
        "show",
        help="show the details of one host",
        description="Print everything known about a single host.",
    )
    p_show.add_argument("name", help="name of the host to show")
    p_show.add_argument("--json", action="store_true", help="output machine-readable JSON")
    p_show.set_defaults(func=cmd_show)

    # status ----------------------------------------------------------------
    p_status = sub.add_parser(
        "status",
        help="check whether hosts are reachable",
        description="Probe one host, or every registered host, for reachability.",
    )
    p_status.add_argument(
        "name",
        nargs="?",
        help="host name or address to probe (default: all registered hosts)",
    )
    p_status.add_argument(
        "-t",
        "--tcp",
        type=int,
        metavar="PORT",
        help="probe a TCP port instead of using ICMP ping",
    )
    p_status.add_argument(
        "--timeout",
        type=float,
        default=2.0,
        metavar="SECONDS",
        help="per-probe timeout (default: %(default)ss)",
    )
    p_status.add_argument("--json", action="store_true", help="output machine-readable JSON")
    p_status.set_defaults(func=cmd_status)

    return parser


# --------------------------------------------------------------------------- #
# Registry loading
# --------------------------------------------------------------------------- #
def _load_registry(args: argparse.Namespace) -> HostRegistry:
    from pathlib import Path

    path = Path(args.config).expanduser() if args.config else default_config_path()
    registry = HostRegistry(path)
    registry.load()
    return registry


# --------------------------------------------------------------------------- #
# Command implementations
# --------------------------------------------------------------------------- #
def cmd_wake(args: argparse.Namespace) -> int:
    registry = _load_registry(args)

    # Resolve the target into concrete connection settings.
    if not args.mac and args.target in registry:
        host = registry.get(args.target)
        mac = host.mac
        broadcast = args.broadcast or host.broadcast or DEFAULT_BROADCAST
        port = args.port or host.port or DEFAULT_PORT
        secureon = args.secureon or host.secureon
        label = f"{host.name} ({mac})"
    else:
        try:
            mac = normalize_mac(args.target)
        except InvalidMACError:
            if args.mac:
                raise
            _err(
                f"no host named {args.target!r} and it is not a valid MAC address. "
                "Use 'pcswitch list' to see registered hosts, or pass a MAC "
                "like 11:22:33:44:55:66."
            )
            return EXIT_ERROR
        broadcast = args.broadcast or DEFAULT_BROADCAST
        port = args.port or DEFAULT_PORT
        secureon = args.secureon
        label = mac

    if args.repeat < 1:
        _err("--repeat must be at least 1")
        return EXIT_ERROR

    send_magic_packet(
        mac,
        ip=broadcast,
        port=port,
        repeat=args.repeat,
        interface=args.interface,
        secureon=secureon,
    )

    suffix = "" if args.repeat == 1 else f" x{args.repeat}"
    ok = _paint("✓", "32;1", sys.stdout)
    _info(f"{ok} Sent magic packet to {label} via {broadcast}:{port}{suffix}")
    if args.verbose:
        _info(f"  mac={mac} broadcast={broadcast} port={port} repeat={args.repeat}")
    return EXIT_OK


def cmd_add(args: argparse.Namespace) -> int:
    registry = _load_registry(args)
    host = Host(
        name=args.name,
        mac=args.mac,
        broadcast=args.broadcast,
        port=args.port,
        secureon=args.secureon,
        description=args.description,
    )
    existed = host.name in registry
    registry.add(host, overwrite=args.force)
    registry.save()

    verb = "Updated" if existed else "Added"
    _info(f"{verb} host {host.name!r} ({host.mac})")
    return EXIT_OK


def cmd_remove(args: argparse.Namespace) -> int:
    registry = _load_registry(args)
    registry.remove(args.name)
    registry.save()
    _info(f"Removed host {args.name!r}")
    return EXIT_OK


def _host_status(host: Host, *, tcp: int | None, timeout: float) -> bool:
    # Probe by host name. Status needs a unicast address, not the broadcast
    # used for waking, so we use the registered name (which doubles as the
    # hostname on most home/LAN setups).
    if tcp is not None:
        return tcp_probe(host.name, tcp, timeout=timeout)
    return ping(host.name, timeout=timeout)


def cmd_list(args: argparse.Namespace) -> int:
    registry = _load_registry(args)
    hosts = list(registry)

    if args.json:
        payload = []
        for h in hosts:
            entry = {"name": h.name, **h.to_dict()}
            if args.status:
                entry["online"] = _host_status(h, tcp=None, timeout=2.0)
            payload.append(entry)
        print(json.dumps(payload, indent=2))
        return EXIT_OK

    if not hosts:
        path = registry.path
        _info("No hosts registered yet.")
        _info(f"Add one with:  {PROG} add <name> --mac <MAC>")
        if args.verbose and path is not None:
            _info(f"(registry: {path})")
        return EXIT_OK

    name_w = max(len("NAME"), *(len(h.name) for h in hosts))
    mac_w = max(len("MAC"), *(len(h.mac) for h in hosts))
    header = f"{'NAME':<{name_w}}  {'MAC':<{mac_w}}"
    if args.status:
        header += "  STATUS"
    header += "  DESCRIPTION"
    _info(_paint(header, "1", sys.stdout))

    for h in hosts:
        row = f"{h.name:<{name_w}}  {h.mac:<{mac_w}}"
        if args.status:
            up = _host_status(h, tcp=None, timeout=2.0)
            dot = _paint("● up  ", "32", sys.stdout) if up else _paint("○ down", "31", sys.stdout)
            row += f"  {dot}"
        row += f"  {h.description or ''}"
        _info(row.rstrip())
    return EXIT_OK


def cmd_show(args: argparse.Namespace) -> int:
    registry = _load_registry(args)
    host = registry.get(args.name)

    if args.json:
        print(json.dumps({"name": host.name, **host.to_dict()}, indent=2))
        return EXIT_OK

    fields = [
        ("Name", host.name),
        ("MAC", host.mac),
        ("Broadcast", host.broadcast or f"{DEFAULT_BROADCAST} (default)"),
        ("Port", host.port if host.port is not None else f"{DEFAULT_PORT} (default)"),
        ("SecureOn", host.secureon or "—"),
        ("Description", host.description or "—"),
    ]
    label_w = max(len(label) for label, _ in fields)
    for label, value in fields:
        _info(f"{_paint(f'{label:<{label_w}}', '1', sys.stdout)}  {value}")
    return EXIT_OK


def cmd_status(args: argparse.Namespace) -> int:
    registry = _load_registry(args)

    # Build the list of (label, address) pairs to probe.
    targets: list[tuple[str, str]] = []
    if args.name:
        if args.name in registry:
            targets.append((args.name, args.name))
        else:
            # Treat as a raw hostname / IP address.
            targets.append((args.name, args.name))
    else:
        targets = [(h.name, h.name) for h in registry]
        if not targets:
            _info("No hosts registered yet — pass a name or address to probe.")
            return EXIT_OK

    results: list[tuple[str, bool]] = []
    for label, addr in targets:
        if args.tcp is not None:
            up = tcp_probe(addr, args.tcp, timeout=args.timeout)
        else:
            up = ping(addr, timeout=args.timeout)
        results.append((label, up))

    if args.json:
        print(json.dumps([{"name": n, "online": up} for n, up in results], indent=2))
    else:
        for label, up in results:
            if up:
                marker = _paint("● up  ", "32;1", sys.stdout)
            else:
                marker = _paint("○ down", "31;1", sys.stdout)
            _info(f"{marker}  {label}")

    # Exit non-zero if anything is down, so scripts can branch on it.
    return EXIT_OK if all(up for _, up in results) else EXIT_ERROR


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #
def main(argv: Sequence[str] | None = None) -> int:
    """Parse ``argv`` and dispatch to a command. Returns a process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except PcSwitchError as exc:
        _err(str(exc))
        return EXIT_ERROR
    except KeyboardInterrupt:  # pragma: no cover - interactive only
        _err("interrupted")
        return 130
    except OSError as exc:
        _err(f"network error: {exc}")
        return EXIT_ERROR


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
