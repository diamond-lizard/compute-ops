#!/usr/bin/env python3
# Check the disposal evidence rules against deliberate violations with make check.
"""Show that the WAL, shared-memory and open-mode rules detect real writes."""

import hashlib
from typing import TYPE_CHECKING

import pytest
from mount_state import preserved, wal_kept
from mount_table import CASES

from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.layout_entries import RECEIPT

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from mount_state import Wal

_EMPTY = (0, hashlib.sha256(b"").hexdigest())
_FRAMES = (4152, "a" * 64)
_MORE = (8272, "b" * 64)
_URI = f"file:///state/active/{DATABASE}"
_RO = ("sqlite3.connect", _URI + "?mode=ro")


@pytest.mark.parametrize(
    ("before", "after", "kept"),
    [
        (None, None, True),
        (None, _EMPTY, True),  # A read-only open creates an empty WAL.
        (None, _FRAMES, False),  # A commit with no earlier WAL.
        (_EMPTY, _EMPTY, True),
        (_EMPTY, _FRAMES, False),  # A commit after an earlier read.
        (_FRAMES, _FRAMES, True),
        (_FRAMES, _MORE, False),  # Further frames appended.
        (_FRAMES, _EMPTY, False),  # A checkpoint reset the WAL.
        (_FRAMES, None, False),  # A checkpoint removed the WAL.
    ],
)
def test_wal_rule(before: Wal, after: Wal, *, kept: bool) -> None:
    assert wal_kept(before, after) is kept


@pytest.mark.parametrize(
    ("opens", "allowed"),
    [
        ([], False),  # The confirming read-only open must actually happen.
        ([_RO], True),
        ([_RO, _RO], True),
        ([("sqlite3.connect", _URI + "?mode=rw")], False),
        ([("sqlite3.connect", _URI + "?mode=rwc")], False),
        ([("sqlite3.connect", _URI + "?mode=ro&mode=rw")], False),  # Last mode wins.
        ([_RO, ("sqlite3.connect", _URI + "?mode=rw")], False),
        ([("sqlite3.connect", _URI.removeprefix("file://") + "?mode=ro")], False),
        ([("open", "/state/active/" + DATABASE + "-wal")], False),
    ],
)
def test_disposal_opens(opens: list[tuple[str, str]], *, allowed: bool) -> None:
    assert CASES["disposal"].permits(opens) is allowed


def _write(name: str, data: bytes = b"changed") -> Callable[[Path], object]:
    return lambda active: (active / name).write_bytes(data)


@pytest.mark.parametrize(
    ("change", "kept"),
    [
        (_write(DATABASE + "-shm"), True),  # Readers update their read marks.
        (_write(DATABASE + "-wal", b""), True),  # Compared by the WAL rule instead.
        (_write(DATABASE), False),
        (_write("unexpected"), False),
    ],
)
def test_disposal_preservation(
    tmp_path: Path, change: Callable[[Path], object], *, kept: bool
) -> None:
    root = tmp_path / "state"
    active = root / "active"
    (root / "stage-0").mkdir(parents=True)
    (root / RECEIPT).write_bytes(b"receipt")
    active.mkdir()
    (active / DATABASE).write_bytes(b"main")
    (active / (DATABASE + "-shm")).write_bytes(b"index")
    before = preserved(CASES["disposal"], root)
    change(active)
    assert (preserved(CASES["disposal"], root) == before) is kept
