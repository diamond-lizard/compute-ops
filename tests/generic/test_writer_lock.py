#!/usr/bin/env python3
# Run writer scope and exclusion cases with make pytest.
"""Protect the whole state area independently of individual SQLite transactions."""

import os
from concurrent.futures import ThreadPoolExecutor
from copy import copy
from typing import TYPE_CHECKING

import pytest

from compute_ops.core.state.locks import WriterBusyError, WriterLock, writer
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def _nested(owner: WriterLock, root: Path) -> None:
    """Use the borrowed root without reopening the lock or extending its life."""
    directory = owner.require_root(root)
    assert os.path.samestat(os.fstat(directory), root.stat())
    assert not os.get_inheritable(directory)


def test_exclusion_spans_nested_work_and_root_alias(tmp_path: Path) -> None:
    root = tmp_path / "state"
    alias = tmp_path / "alias"
    alias.symlink_to(root, target_is_directory=True)
    with writer(root, create=True) as owner:
        original = (root / "writer.lock").stat()
        _nested(owner, alias)
        with (
            pytest.raises(WriterBusyError, match="check status") as busy,
            writer(alias),
        ):
            pytest.fail("a nested acquire must not permit dispatch")
        assert str(root) in str(busy.value)
        _nested(owner, root)
    with writer(alias) as successor:
        _nested(successor, root)
        assert os.path.samestat(original, (root / "writer.lock").stat())
        with pytest.raises(StateError, match="expired"):
            owner.require_root(root)


def test_independent_roots_cannot_exchange_or_copy_authority(tmp_path: Path) -> None:
    other = tmp_path / "other"
    with writer(tmp_path, create=True) as first, writer(other, create=True) as second:
        _nested(first, tmp_path)
        _nested(second, other)
        with pytest.raises(StateError, match="different"):
            first.require_root(other)
        with pytest.raises(StateError, match="another execution"):
            copy(first).require_root(tmp_path)


def test_cross_thread_borrow_is_refused(tmp_path: Path) -> None:
    with writer(tmp_path, create=True) as owner, ThreadPoolExecutor(1) as pool:
        future = pool.submit(owner.require_root, tmp_path)
        with pytest.raises(StateError, match="another execution"):
            future.result(timeout=10)
        _nested(owner, tmp_path)


@pytest.mark.parametrize("error", [KeyboardInterrupt, OSError])
def test_unwind_does_not_replace_body_error_or_leak_lock(
    tmp_path: Path,
    error: type[BaseException],
) -> None:
    message = "interrupted while holding writer"
    with pytest.raises(error, match=message), writer(tmp_path, create=True) as owner:
        raise error(message)
    with writer(tmp_path) as successor:
        _nested(successor, tmp_path)
        with pytest.raises(StateError, match="expired"):
            owner.require_root(tmp_path)
