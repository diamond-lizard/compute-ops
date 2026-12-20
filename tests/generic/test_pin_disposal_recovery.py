#!/usr/bin/env python3
# Check pin disposal is audited, and still guarded, while a recovery is pending.
"""A removing slot is retired by a recorded disposal, so recovery can settle."""

from typing import TYPE_CHECKING

import pytest
from deletion_support import LIVE
from installation_support import restore_copy
from pin_support import removing_instance, slot_file, slot_state
from recovery_execution_support import actions
from state_fixtures import viewed
from state_support import ACCOUNT, SECOND

from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_disposal import dispose
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path

ME = LIVE.identity


def restored_removing(root: Path) -> None:
    """Leave a removing slot with its file in a restored copy awaiting recovery."""
    removing_instance(root)
    restore_copy(root, local_evidence(root).observed)
    with viewed(root) as db:
        assert pending_recovery(db) is not None


def test_disposal_under_recovery_is_recorded_once_and_replays_quietly(
    tmp_path: Path,
) -> None:
    restored_removing(tmp_path)
    with writer(tmp_path) as owner:
        dispose(owner, ACCOUNT, ME, 20)
        done = local_evidence(tmp_path)
        dispose(owner, ACCOUNT, ME, 21)
        assert local_evidence(tmp_path) == done
    assert slot_state(tmp_path) == "retired"
    assert not slot_file(tmp_path).exists()
    assert actions(tmp_path) == ["dispose"]
    with viewed(tmp_path) as db:
        row = db.execute("SELECT kind, native_id FROM restoration_action")
        assert row.fetchall() == [("instance", ME.native_id)]


def test_a_foreign_account_is_refused_under_recovery(tmp_path: Path) -> None:
    restored_removing(tmp_path)
    with writer(tmp_path) as owner, pytest.raises(StateError, match="account"):
        dispose(owner, SECOND, ME, 20)
    assert slot_file(tmp_path).exists()
    assert slot_state(tmp_path) == "removing"
    assert actions(tmp_path) == []
