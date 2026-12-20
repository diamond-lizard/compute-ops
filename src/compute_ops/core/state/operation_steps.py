#!/usr/bin/env python3
# Run one guarded SQL transaction for the operation this writer is executing.
"""Never keep the installation guard or a transaction across provider calls."""

from contextlib import contextmanager
from typing import TYPE_CHECKING

from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_write import write

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterator

    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.operation_write import Decision
    from compute_ops.core.state.recovery_progress import Resolution


@contextmanager
def step(
    owner: WriterLock,
    decision: Decision,
    op_id: str,
    audit: Resolution | None = None,
) -> Iterator[sqlite3.Connection]:
    """Yield a connection for exactly one transaction of the current operation.

    The writer must still own this operation's execution lock. The decision's
    stamp and verified account guard the commit, and a recovery audit is
    recorded when one is supplied. Nothing is held once the block exits.
    """
    owner.activity.require_current(op_id)
    with installation(owner.root, owner) as tree, write(tree, decision, audit) as db:
        yield db


def finish(owner: WriterLock, op_id: str) -> None:
    """Release the execution lock of the current operation.

    Durable state is untouched: obligations stay unfinished and a later writer
    can resume the operation. Only the running operation may finish.
    """
    owner.activity.require_current(op_id)
    owner.activity.release()
