#!/usr/bin/env python3
# Retire an obsolete execution lock file under exclusive installation access.
"""Removal is independent of history transfer and never touches live work."""

from typing import TYPE_CHECKING

from vast_engine.state import operation_locks
from vast_engine.state.database import snapshot
from vast_engine.state.installation import installation
from vast_engine.state.operation_state import require_obsolete

if TYPE_CHECKING:
    from vast_engine.state.locks import WriterLock


def retire(owner: WriterLock, op_id: str) -> bool:
    """Remove only provably obsolete objects, independently of history transfer."""
    owner.activity.require_idle()
    with installation(owner.root, owner, exclusive=True) as tree:
        with snapshot(tree) as db:
            require_obsolete(db, op_id)
        return operation_locks.remove_idle(tree, op_id)
