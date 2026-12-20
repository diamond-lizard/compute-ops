#!/usr/bin/env python3
# Arrange a rental's pin evidence and assess its staged copies in tests.
"""Real SQL provenance from a settled or pending bootstrap and a real stage."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

from backup_pins_support import parent_of, put, settled, take
from pin_support import fingerprints

from compute_ops.core.state.pin_slots import slot_name

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.state.backup_pins_compare import Finding
    from compute_ops.core.state.pin_files import Reader

ONE = slot_name(1)
TWO = slot_name(2)
GOOD = b"key SHA256:first\n"
OTHER = b"key SHA256:other\n"
NEW = b"key SHA256:new\n"
ELSEWHERE = "other.invalid:22"


def nothing(_: Path) -> None:
    """Leave the installation as arranged."""


def assess(
    tmp_path: Path,
    key: bytes | None = GOOD,
    stop: str = "mount",
    setup: Callable[[Path], object] = nothing,
    reader: Reader = fingerprints,
) -> tuple[Finding, ...]:
    """Settle a rental to ``stop``, write slot 1's file, adjust, then assess."""
    root = tmp_path / "state"
    settled(root, stop)
    if key is not None:
        put(root, ONE, key)
    setup(root)
    with parent_of(tmp_path) as base:
        return take(root, base, reader).found


def edit(root: Path, sql: str, *args: str) -> None:
    """Change stored evidence through a separate connection, as damage would."""
    with closing(sqlite3.connect(root / "active" / "state.sqlite3")) as db:
        db.execute(sql, args)
        db.commit()
