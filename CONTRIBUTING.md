# Contributing to PcSwitch

Thanks for your interest in improving PcSwitch! This project aims to stay
small, dependency-free, and well-tested, so contributions that keep it that way
are especially welcome.

## Getting set up

```console
git clone https://github.com/CBaileyDev/PcSwitch.git
cd PcSwitch
python -m venv .venv && source .venv/bin/activate   # optional but recommended
pip install -e ".[dev]"
```

## Before you open a pull request

Please make sure all of the following pass locally — these are exactly what CI
runs:

```console
ruff check .       # lint
ruff format .      # format (run to fix; CI uses --check)
mypy               # strict type-checking
pytest             # tests
```

## Guidelines

- **Keep runtime dependencies at zero.** Everything in `src/pcswitch` must rely
  only on the Python standard library. Development-only tools belong in the
  `dev` optional-dependencies group.
- **Add tests** for any new behavior or bug fix. Aim to test edge cases, not
  just the happy path. Tests must not make real network calls — mock the socket
  or subprocess layer (see existing tests for patterns).
- **Type everything.** The package is checked with `mypy --strict`.
- **Match the existing style.** `ruff format` is the source of truth for
  formatting; the line length is 99.
- **Update docs** (`README.md`) and the **`CHANGELOG.md`** `[Unreleased]`
  section when you change user-facing behavior.
- **Write clear commit messages** describing the "why", not just the "what".

## Reporting bugs and requesting features

Open an issue on GitHub with as much detail as you can: what you expected, what
happened, your OS and Python version, and the exact command you ran.
