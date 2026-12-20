#!/usr/bin/env python3
# Read which recorded volumes of the proven account nothing currently reserves.
"""One guarded snapshot; no provider call is ever made while it is open."""

from typing import TYPE_CHECKING

from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.resource_inventory import recorded_all
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.volume_risk import require_reusable
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path

    from compute_ops.providers.base.verified_account import VerifiedAccount


def reusable_volumes(root: Path, proof: VerifiedAccount) -> list[ResourceId]:
    """Return recorded volumes of the proven account that nothing reserves."""
    with installation(root) as tree, snapshot(tree) as db:
        verify_account(db, proof)
        volumes = [
            item.target.identity
            for item in recorded_all(db)
            if item.target.kind is ResourceKind.VOLUME
            and item.target.identity.provider == proof.provider
        ]
        return [volume for volume in volumes if is_reusable(db, volume)]


def is_reusable(db: sqlite3.Connection, volume: ResourceId) -> bool:
    """Return whether no unresolved deletion or reserved rental holds a volume."""
    try:
        require_reusable(db, volume)
    except StateError:
        return False
    return True
