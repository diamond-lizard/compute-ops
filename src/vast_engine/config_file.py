"""Locating and creating the operator's own speakjump-ops configuration file.

Every speakjump-ops setting lives in a single file belonging to the operator,
kept outside this repository so that it can never be committed by accident and
so that a future copy of this project adapted to another program gets its own
configuration directory for free.

This module knows only where that file belongs, and how to create it from an
example without ever destroying one that already exists. Nothing here
understands what any individual setting means; reading and validating the file's
contents is a separate concern.
"""

import os
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping

CONFIG_DIR_NAME = "speakjump-ops"
CONFIG_FILE_NAME = "config.yml"


class ConfigAlreadyExistsError(Exception):
    """Raised rather than overwriting a configuration file that already exists.

    Silently replacing a live configuration would discard the operator's own
    settings, and could quietly repoint the tool at the wrong `pass` entry or
    the wrong SSH key, so this is always an error rather than a warning.
    """

    def __init__(self, path: Path) -> None:
        """Record which path was already occupied, so a caller can report it."""
        self.path = path
        super().__init__(f"configuration file already exists: {path}")


def config_home(env: Mapping[str, str]) -> Path:
    """Return the base directory holding per-user configuration.

    Follows the XDG convention: ``XDG_CONFIG_HOME`` when it is set to something
    non-empty, and ``~/.config`` otherwise. The environment is passed in as an
    ordinary argument rather than read from a global, so that a test can point
    it at a temporary directory without touching the real one.
    """
    configured = env.get("XDG_CONFIG_HOME", "").strip()
    if configured:
        return Path(configured)
    return Path.home() / ".config"


def config_path(env: Mapping[str, str]) -> Path:
    """Return the full path of the operator's own configuration file."""
    return config_home(env) / CONFIG_DIR_NAME / CONFIG_FILE_NAME


def seed_config(example: str, destination: Path) -> None:
    """Write ``example`` to ``destination``, refusing to overwrite.

    The file is created exclusively and readable only by its owner, in one
    operation, so that neither a pre-existing file nor a racing second caller
    can result in an operator's configuration being overwritten.

    Raises ConfigAlreadyExistsError if anything is already at that path.
    """
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    try:
        descriptor = os.open(destination, flags, 0o600)
    except FileExistsError as error:
        raise ConfigAlreadyExistsError(destination) from error
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        stream.write(example)
