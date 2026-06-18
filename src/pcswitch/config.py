"""Resolve where the host registry lives on disk.

Resolution order (first match wins):

1. The ``PCSWITCH_CONFIG`` environment variable, if set.
2. ``$XDG_CONFIG_HOME/pcswitch/hosts.json`` (Linux/BSD convention).
3. ``%APPDATA%\\pcswitch\\hosts.json`` on Windows.
4. ``~/.config/pcswitch/hosts.json`` as the cross-platform fallback.
"""

from __future__ import annotations

import os
from pathlib import Path

#: Environment variable that overrides the config location entirely.
ENV_VAR = "PCSWITCH_CONFIG"

#: Name of the registry file within the config directory.
CONFIG_FILENAME = "hosts.json"

#: Application sub-directory created inside the chosen config root.
APP_DIRNAME = "pcswitch"


def default_config_path() -> Path:
    """Return the path to the host registry, honoring the resolution order."""
    override = os.environ.get(ENV_VAR)
    if override:
        return Path(override).expanduser()

    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg).expanduser() / APP_DIRNAME / CONFIG_FILENAME

    if os.name == "nt":
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata) / APP_DIRNAME / CONFIG_FILENAME

    return Path.home() / ".config" / APP_DIRNAME / CONFIG_FILENAME
