#!/usr/bin/env python3
# Imported by forgetting: what to do about a listed or unverified instance.
"""--force is named only where it would get past the refusal it follows."""

from typing import TYPE_CHECKING

from compute_ops.core.state.adoption_past import require_no_delete
from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.instance_readable import forcible
from compute_ops.core.state.instance_selection import select_records
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.returned_history import record_gone
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path

    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount


def forced(command: str, instance: ResourceId) -> str:
    """Spell the command which discards an instance's records anyway."""
    name = f"{instance.provider}:{instance.native_id}"
    return f"'{command} forget --instance {name} --force'"


def _keepable(db: sqlite3.Connection, instance: ResourceId) -> bool:
    """Say whether adopt accepts this recorded instance now: only one gone."""
    record = recorded(db, instance, ResourceKind.INSTANCE)
    if record is None or record_gone(db, record) is None:
        return False
    try:
        require_no_delete(db, instance)
    except StateError:
        return False
    return True


def advice(
    root: Path,
    proof: VerifiedAccount,
    instance: ResourceId,
    command: str,
    *,
    listed: bool,
) -> str | None:
    """Return what to do about a listed or unverified instance with a record."""
    with installation(root) as tree, snapshot(tree) as db:
        verify_account(db, proof)
        if not forcible(db, select_records(db, instance)):
            return None
        keepable = listed and _keepable(db, instance)
    force = forced(command, instance)
    if not listed:
        return (
            "Try again later. If it keeps failing, check the Vast console; "
            f"{force} then discards its records without knowing"
        )
    name = f"{instance.provider}:{instance.native_id}"
    keep = "leave its record to keep it"
    if keepable:
        keep = f"keep it with '{command} adopt --instance {name}'"
    return (
        f"Destroy it with '{command} destroy-instance {name}', or {keep}. "
        f"{force} discards its records anyway, although it keeps billing"
    )
