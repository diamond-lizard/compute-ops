#!/usr/bin/env python3
# Exercise refusal inside the same workflows used by the state entry points.
"""Reject before state preparation, writable sync, pin access or staging."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from publication_support import storage
from state_support import ACCOUNT, PrivateWriter

from compute_ops.core.state.connections import _connection
from compute_ops.core.state.installation_access import _access_tree
from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout import Status, inspect_layout
from compute_ops.core.state.locks import _writer, writer
from compute_ops.core.state.publication import ensure_bound
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.sqlite_runtime import require_reader_api
from compute_ops.core.state.tree_access import pinned_tree

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.verified_account import VerifiedAccount


def _unsupported() -> None:
    """Use the real missing-capability refusal, not a replacement workflow."""
    require_reader_api(None, object)


@pytest.mark.parametrize("existing", [True, False])
def test_first_use_refused_before_effects(tmp_path: Path, *, existing: bool) -> None:
    root = tmp_path / "state"
    if existing:
        root.mkdir(mode=0o700)
    verified = False

    def verify() -> VerifiedAccount:
        nonlocal verified
        verified = True
        return ACCOUNT

    with (
        pytest.raises(StateError, match="checkpoint-on-close"),
        _writer(_unsupported, root, create=True) as owner,
    ):
        ensure_bound(owner, storage(tmp_path), verify)
    assert not verified
    assert inspect_installation(root).layout.status is Status.ABSENT
    assert root.exists() is existing
    if existing:
        assert not list(root.iterdir())


def test_refusal_precedes_file_reservation(tmp_path: Path) -> None:
    path = tmp_path / "new.sqlite"
    with (
        pytest.raises(StateError, match="checkpoint-on-close"),
        _connection(_unsupported, path, PrivateWriter(tmp_path), create=True),
    ):
        pytest.fail("opened database")
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("writable", [True, False])
def test_refusal_precedes_grant(tmp_path: Path, *, writable: bool) -> None:
    expected = install(tmp_path)
    observed: list[bytes | None] = []
    with ExitStack() as stack:
        scope = writer(tmp_path, sync_directory=_unexpected_sync)
        owner = stack.enter_context(scope) if writable else None
        guard = stack.enter_context(installation_guard(tmp_path))
        pinned = pinned_tree(stack, guard, owner, None)
        with (
            pytest.raises(StateError, match="checkpoint-on-close"),
            _access_tree(_unsupported, guard, pinned, owner) as tree,
        ):
            observed.append(tree.pin(1))
        layout = inspect_layout(guard)
    assert not observed
    assert layout.status is Status.MANAGED
    assert layout.active == expected.installation_id


def _unexpected_sync(_fd: int) -> None:
    pytest.fail("started writable admission before checking the runtime")
