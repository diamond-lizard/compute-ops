#!/usr/bin/env python3
# Imported by forced forgetting: one guarded read of everything it shows.
"""Read only; the stamp says which state the question was put about."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.forget_text import kept_volume
from compute_ops.core.forgetting import NothingRecordedError
from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.forced_effects import effects
from compute_ops.core.state.installation import installation
from compute_ops.core.state.instance_readable import require_readable
from compute_ops.core.state.instance_selection import select_records
from compute_ops.core.state.term_reads import attached_volume
from compute_ops.core.state.transactions import stamp
from compute_ops.core.state.unseen_queries import FRESH_VOLUME
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.verified_account import key_warning

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path

    from compute_ops.core.state.forced_effects import Effects
    from compute_ops.core.state.instance_found import Records
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount

# A new volume of this rental which is still recorded as existing.
_STANDING = (
    "SELECT 1 FROM attempt v JOIN attempt a USING (op_id) WHERE a.attempt_id = ? "
    "AND v.kind = 'volume' AND v.status = 'confirmed' AND v.gone_at IS NULL"
)


@dataclass(frozen=True, slots=True)
class Look:
    """What one snapshot shows: the records, what goes with them and the warning."""

    observed: Stamp
    records: Records
    effects: Effects
    volume: str | None
    warning: str


def _volume(db: sqlite3.Connection, records: Records, command: str) -> str | None:
    """Say what happens to a volume of the target's rental, if one still stands."""
    target = records.target
    if target is None or target.attempt_id is None or target.made_by is None:
        return None
    attempt = (target.attempt_id,)
    fresh = db.execute(FRESH_VOLUME, attempt).fetchone() is not None
    if fresh and db.execute(_STANDING, attempt).fetchone() is None:
        return None
    attached = attached_volume(db, target.attempt_id)
    return kept_volume(attached, fresh=fresh, command=command)


def look(root: Path, proof: VerifiedAccount, named: ResourceId, command: str) -> Look:
    """Read what the ID leads to, refusing where there is nothing to discard."""
    with installation(root) as tree, snapshot(tree) as db:
        verify_account(db, proof)
        records = select_records(db, named, interrupted=True)
        if records.target is None and not records.keys:
            raise NothingRecordedError(named.native_id)
        require_readable(db, records)
        going = effects(db, records)
        volume = _volume(db, records, command)
        observed = stamp(db)
    sighted = proof.sees_every_instance
    warning = key_warning(ResourceKind.INSTANCE, sees_every_instance=sighted)
    return Look(observed, records, going, volume, warning)
