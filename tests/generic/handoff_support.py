#!/usr/bin/env python3
# Drive the real exhaustion-to-cleanup transition with make pytest.
"""Exhaust the instance budget while preserving the fresh volume's only try."""

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

from attempt_support import FRESH, INSTANCE, identified, prepared
from deletion_support import DISK, LIVE
from installation_support import install
from operation_support import busy, decision, destroy, start, update
from state_support import ACCOUNT

from vast_engine.state.cleanup import recover_rental
from vast_engine.state.cleanup_intent import authorize_cleanup
from vast_engine.state.confirmation import confirm
from vast_engine.state.database import snapshot
from vast_engine.state.delete_evidence import DeleteReport, Reply
from vast_engine.state.deletions import Deletion, deletion
from vast_engine.state.dispatch import record_dispatch
from vast_engine.state.installation import Installation, installation
from vast_engine.state.locks import WriterLock, writer
from vast_engine.state.operation_effects import Receipt
from vast_engine.state.operation_handoff import debit, settle
from vast_engine.state.operation_ids import OperationIds
from vast_engine.state.operation_write import Decision, write
from vast_engine.state.recovery_progress import Resolution


def exhausted(root: Path) -> Deletion:
    """Stop with a terminal failed rental whose cleanup can still reopen."""
    install(root)
    with writer(root) as owner:
        volume = start(owner, replace(FRESH, cleanup_limit=1))
        op_id = volume.op_id
        with update(owner) as db:
            confirm(db, ACCOUNT, identified(volume, DISK.identity.native_id, 2))
        with update(owner) as db:
            machine = record_dispatch(
                OperationIds(db, op_id), ACCOUNT, prepared(INSTANCE), 3
            )
        with update(owner) as db:
            confirm(db, ACCOUNT, identified(machine, LIVE.identity.native_id, 4))
        with update(owner) as db:
            recover_rental(db, ACCOUNT, op_id, 5)
        with update(owner) as db:
            intent = authorize_cleanup(db, ACCOUNT, op_id, LIVE, 6)
        charged = debit(owner, decision(owner, 7), intent, LIVE)
        assert busy(root, op_id)
        settle(owner, decision(owner, 8), Receipt(charged, DeleteReport(Reply.REFUSED)))
        assert not busy(root, op_id)
    return intent


def explicit(owner: WriterLock) -> tuple[Deletion, Receipt]:
    """Return one charged explicit operation and a confirmed reply."""
    intent = destroy(owner)
    charged = debit(owner, decision(owner, 11), intent, LIVE)
    return intent, Receipt(charged, DeleteReport(Reply.DELETED))


def check_outcome(root: Path, old: Deletion, key: str, *, committed: bool) -> None:
    """Both sides move together, without renewing or refunding either charge."""
    with installation(root) as tree, snapshot(tree.path) as db:
        spent = deletion(db, old.delete_id)
        latest = deletion(db, key)
        assert spent.remaining == 0
        assert latest.remaining == 0
        assert latest.in_flight is not committed
        state = db.execute(
            "SELECT stage, disposition FROM operation WHERE op_id = ?",
            (old.op_id,),
        ).fetchone()
        if committed:
            assert state == ("cleanup_volume", "unresolved")
        else:
            assert state == ("cleanup_instance", "failed")


@contextmanager
def boundary(
    tree: Installation,
    choice: Decision,
    audit: Resolution | None,
    *,
    pause: Callable[[], None],
    after: bool,
) -> Iterator[sqlite3.Connection]:
    """Stop immediately before or after real commit while still under the guard."""
    with write(tree, choice, audit) as db:
        yield db
        if not after:
            pause()
    if after:
        pause()
