#!/usr/bin/env python3
# Retire an obsolete execution lock file under exclusive installation access.
"""Removal is independent of history transfer and never touches live work."""

from typing import TYPE_CHECKING

from compute_ops.core.state import operation_locks
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_state import require_obsolete

if TYPE_CHECKING:
    from compute_ops.core.state.locks import WriterLock


def retire(owner: WriterLock, op_id: str) -> bool:
    """Remove only provably obsolete objects, independently of history transfer."""
    owner.activity.require_idle()
    with installation(owner.root, owner, exclusive=True) as tree:
        with snapshot(tree) as db:
            require_obsolete(db, op_id)
        return operation_locks.remove_idle(tree, op_id)
