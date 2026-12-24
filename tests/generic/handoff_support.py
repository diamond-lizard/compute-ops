#!/usr/bin/env python3
# Drive the real exhaustion-to-cleanup transition with make pytest.
"""Exhaust the instance budget while preserving the fresh volume's only try."""

from dataclasses import replace
from typing import TYPE_CHECKING

from attempt_support import FRESH, INSTANCE, identified, prepared
from deletion_support import DISK, LIVE
from installation_support import install
from operation_support import busy, decision, destroy, start, update
from state_support import ACCOUNT

from compute_ops.core.state.cleanup import recover_rental
from compute_ops.core.state.cleanup_intent import authorize_cleanup
from compute_ops.core.state.confirmation import confirm
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import DeleteReport, Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.deletions import Deletion, deletion
from compute_ops.core.state.dispatch import record_dispatch
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import WriterLock, writer
from compute_ops.core.state.operation_effects import Receipt
from compute_ops.core.state.operation_handoff import debit, settle
from compute_ops.core.state.operation_ids import OperationIds

if TYPE_CHECKING:
    from pathlib import Path


def exhausted(root: Path, reply: Reply = Reply.REFUSED, limit: int = 1) -> Deletion:
    """Stop with a terminal failed rental whose cleanup can still reopen.

    Its instance delete ends on ``reply``: spent tries, or an acknowledgement.
    """
    install(root)
    with writer(root) as owner:
        volume = start(owner, replace(FRESH, cleanup_limit=limit))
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
        settle(owner, decision(owner, 8), Receipt(charged, DeleteReport(reply)))
        assert not busy(root, op_id)
    return intent


def explicit(owner: WriterLock) -> tuple[Deletion, Receipt]:
    """Return one charged explicit operation and a confirmed reply."""
    intent = destroy(owner)
    charged = debit(owner, decision(owner, 11), intent, LIVE)
    gone = replace(LIVE, presence=Presence.ABSENT)
    return intent, Receipt(charged, DeleteReport(Reply.NOT_FOUND, gone))


def check_outcome(root: Path, old: Deletion, key: str, *, committed: bool) -> None:
    """Both sides move together, without renewing or refunding either charge."""
    with installation(root) as tree, snapshot(tree) as db:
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
