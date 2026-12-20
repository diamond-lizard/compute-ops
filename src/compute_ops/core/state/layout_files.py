#!/usr/bin/env python3
# Inspect bounded management records and private subdirectories under a guard.
"""Never raw-open SQLite components or infer management from directory names."""

import os
from contextlib import ExitStack
from typing import TYPE_CHECKING

from compute_ops.core.state.layout_entries import MARKER, RECEIPT
from compute_ops.core.state.managed_paths import open_existing, pin_directory
from compute_ops.core.state.publication_receipt import (
    LIMIT,
    Stable,
    Switch,
    parse_marker,
    parse_receipt,
)
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def _read(directory: int, name: str) -> bytes:
    with ExitStack() as stack:
        fd = open_existing(stack, directory, name)
        with os.fdopen(fd, "rb", closefd=False) as stream:
            return stream.read(LIMIT + 1)


def read_receipt(root: Path, directory: int) -> Stable | Switch:
    """Read only an existing safe root witness."""
    try:
        return parse_receipt(_read(directory, RECEIPT))
    except (OSError, StateError) as error:
        message = f"Invalid or unreadable receipt at {root / RECEIPT}; inspect state"
        raise StateError(message) from error


def read_marker(path: Path, directory: int) -> str:
    """Recognise management separately from database contents and usability."""
    try:
        _require_name(os.listdir(directory), MARKER, path)
        return parse_marker(_read(directory, MARKER))
    except (OSError, StateError) as error:
        message = f"Unrecognised installation at {path}; check {MARKER}"
        raise StateError(message) from error


def require_children(path: Path, directory: int) -> None:
    """Require private pin and operation directories, without creating them."""
    names = os.listdir(directory)
    with ExitStack() as stack:
        for name in ("known-hosts", "operations"):
            _require_name(names, name, path)
            pin_directory(stack, path / name, directory)


def _require_name(names: list[str], name: str, path: Path) -> None:
    if name not in names:
        message = f"Missing installation directory entry {path / name}; inspect state"
        raise StateError(message)
