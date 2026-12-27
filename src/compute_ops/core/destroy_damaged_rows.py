#!/usr/bin/env python3
# Imported after a destruction failed: check the records it could not do without.
"""Read only. Sound records, or ones a destruction never reads, are not named."""

import sqlite3
from typing import TYPE_CHECKING

from compute_ops.core.destroy_damaged_operation import pending_operation
from compute_ops.core.destroy_damaged_rental import damaged_rental
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.deletions import pending_for
from compute_ops.core.state.installation import installation
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.deletion_port import Target


def damaged_record(root: Path, target: Target) -> str | None:
    """Name the damaged record of the target's destruction, or None.

    Where the records themselves cannot be reached, say nothing: the failure
    which led here then stands.
    """
    probe = TargetCheck(target.identity, target.kind, Presence.UNKNOWN)
    name = f"{target.kind.value} {target.qualified}"
    try:
        with installation(root) as tree, snapshot(tree) as db:
            intent = pending_for(db, probe)
            found = None if intent is None else pending_operation(db, intent, name)
            return found or damaged_rental(db, target, intent)
    except sqlite3.Error, StateError:
        return None
