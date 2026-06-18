# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-06-18

### Added

- Wake-on-LAN magic-packet construction and sending (`pcswitch.wol`), with
  forgiving MAC parsing (colon, hyphen, Cisco-dotted, and bare notations),
  custom broadcast address/port, repeat count, multi-NIC interface selection,
  and optional SecureOn passwords.
- A JSON-backed host registry (`pcswitch.hosts`) with atomic writes and a
  documented, hand-editable schema.
- Reachability probes (`pcswitch.net`): ICMP ping and TCP port connect.
- Cross-platform config-path resolution (`pcswitch.config`) honoring
  `PCSWITCH_CONFIG`, `XDG_CONFIG_HOME`, `%APPDATA%`, and a `~/.config` fallback.
- A full command-line interface: `wake`/`on`, `add`, `remove`/`rm`,
  `list`/`ls`, `show`, and `status`, with `--json` output, `NO_COLOR` support,
  and meaningful exit codes.
- Library exports for `send_magic_packet`, `build_magic_packet`,
  `normalize_mac`, `Host`, and `HostRegistry`.
- Comprehensive test suite, `mypy --strict` typing, `ruff` linting, packaging
  (`pyproject.toml`, console entry point, `py.typed`), and CI across
  Python 3.9–3.13.

[Unreleased]: https://github.com/CBaileyDev/PcSwitch/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/CBaileyDev/PcSwitch/releases/tag/v0.1.0
