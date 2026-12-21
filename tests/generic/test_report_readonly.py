#!/usr/bin/env python3
# Check reports work beside a real writer, change nothing and explain local failures.
"""Reports never take the writer lock, repair, checkpoint or fall back to writing."""

import os
import stat
from contextlib import contextmanager
from itertools import count
from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from held_writer import held_by_child
from report_support import (
    INSTANCE_ANSWER,
    NOW,
    access_of,
    client_for,
    listed,
    tree_state,
)
from retrieval_support import KEY_PATH, Pinned
from state_fixtures import ScriptedOwner
from state_support import ACCOUNT
from wal_pending import pinned_with_log
from wal_support import committed, sidecar

from compute_ops.core.reconcile_types import is_settled
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.state_access import StateAccess
from compute_ops.providers.vast.reconcile import reconcile
from compute_ops.providers.vast.report_instance_source import report_run
from compute_ops.providers.vast.status_view import status_rows

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


def status_of(held: Pinned) -> dict[str, object]:
    """Report on the pinned root and return the status row of its instance."""
    report = reconcile(client_for([listed(9, machine=6)]), access_of(held.bound))
    client = scripted_client(ScriptedTransport([ok(INSTANCE_ANSWER)]))
    return status_rows(report_run(client, None), KEY_PATH, report, held.lookup, NOW)[0]


def test_status_renders_while_another_process_holds_the_writer(tmp_path: Path) -> None:
    held = pinned_with_log(tmp_path)
    before = (tree_state(held.bound.root), local_evidence(held.bound.root))
    with held_by_child(held.bound.root):
        row = status_of(held)
    assert isinstance(row["reach"], str)
    assert "StrictHostKeyChecking=yes" in row["reach"]
    assert (tree_state(held.bound.root), local_evidence(held.bound.root)) == before


def test_reports_leave_records_revisions_and_managed_files_unchanged(
    tmp_path: Path,
) -> None:
    held = pinned_with_log(tmp_path)
    before = (tree_state(held.bound.root), local_evidence(held.bound.root))
    status_of(held)
    reconcile(client_for([]), access_of(held.bound))
    assert (tree_state(held.bound.root), local_evidence(held.bound.root)) == before


@contextmanager
def unreadable(path: Path) -> Iterator[None]:
    """Remove all access to one file, proving the denial is real, then restore."""
    original = stat.S_IMODE(path.stat().st_mode)
    path.chmod(0)
    try:
        assert not os.access(path, os.R_OK), (
            "Run storage checks as an unprivileged user"
        )
        yield
    finally:
        path.chmod(original)


@pytest.mark.parametrize("suffix", ["-wal", "-shm", ""])
def test_an_unreadable_database_file_explains_itself_and_changes_nothing(
    tmp_path: Path, suffix: str
) -> None:
    root = tmp_path / "state"
    committed(root)
    access = StateAccess(root, ScriptedOwner((ACCOUNT,)), count(1).__next__)
    before = tree_state(root)
    transport = ScriptedTransport([])
    refused = pytest.raises(StateError, match="restore owner access")
    with unreadable(sidecar(root, suffix)), refused:
        reconcile(scripted_client(transport), access)
    assert transport.requests == []
    assert tree_state(root) == before
    assert is_settled(reconcile(client_for([]), access))
