#!/usr/bin/env python3
# Accept only a fully readable private copy as incoming evidence.
"""Live, raw, writable and partly unreadable handles are all refused."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

import pytest
from attempt_support import POLICY
from deletion_support import empty_ledger
from exposure_support import rent
from rental_fixtures import running
from restore_preflight_support import damage
from state_fixtures import bind

from compute_ops.core.recovery.preflight_evidence import capture_incoming
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_private_copy_with_an_unresolved_attempt_is_captured(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    sent = rent(ledger, None)
    with snapshot(ledger.path) as db:
        seen = capture_incoming(db, ledger.path)
    (create,) = seen.creates
    assert create.attempt == sent
    assert create.attempt.status is AttemptStatus.UNCONFIRMED
    assert seen.gaps == ()


def test_live_installation_handle_is_refused(tmp_path: Path) -> None:
    with running(bind(tmp_path), POLICY):
        pass
    with (
        installation(tmp_path / "state") as tree,
        snapshot(tree) as db,
        pytest.raises(StateError, match="private copy"),
    ):
        capture_incoming(db, tree.path)


def test_raw_connection_is_refused(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    with closing(sqlite3.connect(ledger.path)) as raw:
        raw.execute("BEGIN")
        with pytest.raises(StateError, match="read-only"):
            capture_incoming(raw, ledger.path)


def test_handle_outside_a_transaction_is_refused(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    with connection(ledger.path) as db, pytest.raises(StateError, match="read-only"):
        capture_incoming(db, ledger.path)


def test_any_gap_refuses_the_incoming_copy(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    sent = rent(ledger, None)
    damage(
        ledger.path, "DELETE FROM instance_terms WHERE attempt_id = ?", sent.attempt_id
    )
    with snapshot(ledger.path) as db, pytest.raises(StateError, match="fully read"):
        capture_incoming(db, ledger.path)
