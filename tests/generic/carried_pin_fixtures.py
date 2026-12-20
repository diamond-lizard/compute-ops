"""Opt-in copies of one closed carried-key installation, not distinct installs."""

from dataclasses import replace
from hashlib import sha256
from shutil import copytree, ignore_patterns
from stat import S_ISDIR, S_ISREG
from typing import TYPE_CHECKING

import pytest
from checked_support import PIN_LINE, kept_pin
from pin_support import slot_file
from state_fixtures import viewed

from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.layout_entries import GUARD, MARKER, RECEIPT, WRITER
from compute_ops.core.state.operation_ids import lock_name
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from retrieval_support import Pinned

    from compute_ops.core.state.transactions import Stamp

_SIDECARS = (f"{DATABASE}-wal", f"{DATABASE}-shm")
_KEY = PIN_LINE.encode()


def _inventory(root: Path) -> dict[Path, tuple[int, int, int, int, bytes]]:
    """Reject non-private files and fingerprint the seed without opening SQLite."""
    active = root / "active"
    directories = {root, active, active / "known-hosts", active / "operations"}
    result = {}
    for path in (root, *root.rglob("*")):
        info = path.lstat()
        if path in directories:
            assert S_ISDIR(info.st_mode), path
            digest = b""
        else:
            assert S_ISREG(info.st_mode), path
            assert info.st_nlink == 1, path
            digest = sha256(path.read_bytes()).digest()
        meta = info.st_mode, info.st_ino, info.st_size, info.st_mtime_ns
        result[path] = (*meta, digest)
    return result


def _expect_layout(root: Path, locks: set[str]) -> None:
    """Match the closed seed to the carried-key fixture's live records."""
    active = root / "active"
    assert {path.name for path in root.iterdir()} == {"active", GUARD, RECEIPT, WRITER}
    entries = {path.name for path in active.iterdir()} - set(_SIDECARS)
    assert entries == {DATABASE, MARKER, "known-hosts", "operations"}
    key = slot_file(root)
    assert set(key.parent.iterdir()) == {key}
    assert key.read_bytes() == _KEY
    assert {path.name for path in (active / "operations").iterdir()} == locks


@pytest.fixture(scope="session")
def carried_seed(
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[tuple[Pinned, Stamp]]:
    """Close all handles before cloning and verify no case touched the seed."""
    parent = tmp_path_factory.getbasetemp() / "carried-pin-seed"
    parent.mkdir(mode=0o700)
    held = kept_pin(parent, carried=True)
    root = held.bound.root
    with viewed(root) as db:
        expected = stamp(db)
        locks = {lock_name(row[0]) for row in db.execute("SELECT op_id FROM operation")}
    wal = root / "active" / _SIDECARS[0]
    assert not wal.exists() or wal.stat().st_size == 0
    before = _inventory(root)
    _expect_layout(root, locks)
    yield held, expected
    assert _inventory(root) == before


@pytest.fixture
def cloned_pin(tmp_path: Path, carried_seed: tuple[Pinned, Stamp]) -> Pinned:
    """Give a single-installation consumer a private pin and normal reader."""
    held, expected = carried_seed
    root = tmp_path / "state"
    assert root != held.bound.root
    copytree(held.bound.root, root, ignore=ignore_patterns(*_SIDECARS))
    with viewed(root) as db:
        assert stamp(db) == expected
    key = slot_file(root)
    assert key.read_bytes() == _KEY
    assert key.stat().st_mode & 0o777 == 0o600
    bound, lookup = replace(held.bound, root=root), replace(held.lookup, root=root)
    clone = replace(held, bound=bound, lookup=lookup)
    assert clone.lookup.root == clone.bound.root == root
    return clone
