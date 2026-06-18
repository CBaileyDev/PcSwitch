"""Enable ``python -m pcswitch`` as an alias for the ``pcswitch`` command."""

from __future__ import annotations

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
