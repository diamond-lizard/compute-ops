#!/usr/bin/env python3
# Leave a committed, uncheckpointed WAL behind by killing a real writer child.
"""A later reader that checkpoints or truncates the log would change the tree."""

import multiprocessing
import signal
from typing import TYPE_CHECKING

from attempt_support import POLICY
from retrieval_support import pinned
from wal_support import sidecar

from compute_ops.core.state.connections import connection
from compute_ops.core.state.creation_result import adopt_manual
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_slots import inspect_pins
from compute_ops.core.state.resources import Observation, Target
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.state.transactions import transaction
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from multiprocessing.connection import Connection
    from pathlib import Path

    from retrieval_support import Pinned

    from compute_ops.providers.base.verified_account import VerifiedAccount


def _commit_and_wait(root: Path, account: VerifiedAccount, channel: Connection) -> None:
    """Adopt one volume in the open database, announce it and wait to be killed."""
    first = local_evidence(root).observed
    identity = ResourceId(account.provider, "7")
    label = f"{POLICY.prefix}_{7:032}"
    seen = Observation(
        Target(identity, ResourceKind.VOLUME, label),
        5,
        inspect_pins(root / "active"),
    )
    with (
        channel,
        writer(root) as owner,
        installation(root, owner) as tree,
        connection(tree.path, tree) as db,
    ):
        with transaction(db, first):
            adopt_manual(db, account, seen, POLICY.prefix)
        channel.send_bytes(b"committed")
        channel.poll(30)


def leave_wal(root: Path, account: VerifiedAccount) -> None:
    """Commit once in a child that is killed before it closes the database."""
    ctx = multiprocessing.get_context("spawn")
    parent, worker = ctx.Pipe()
    child = ctx.Process(target=_commit_and_wait, args=(root, account, worker))
    child.start()
    worker.close()
    try:
        assert parent.poll(20)
        assert parent.recv_bytes() == b"committed"
    finally:
        child.kill()
        child.join(timeout=15)
        parent.close()
    assert child.exitcode == -signal.SIGKILL
    child.close()


def pinned_with_log(parent: Path) -> Pinned:
    """Pin an instance, then leave a committed log no checkpoint has absorbed."""
    held = pinned(parent)
    leave_wal(held.bound.root, held.bound.account)
    assert sidecar(held.bound.root, "-wal").stat().st_size > 0
    return held
