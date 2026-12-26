#!/usr/bin/env python3
# Read, without writing, what the local state says about one resource to preview.
"""A guarded snapshot, then a recheck once the provider has been asked."""

from typing import TYPE_CHECKING

from compute_ops.core.destroy_recovery_preview import read_progress
from compute_ops.core.preview_record import Recorded
from compute_ops.core.state.awaited_absence import awaits_absence
from compute_ops.core.state.bindings import require_proof, verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.installation import installation
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.send_first import sends_first
from compute_ops.core.state.slot_agreement import require_matching_record
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.state.term_reads import accepted_terms
from compute_ops.core.state.transactions import stamp
from compute_ops.core.state.unseen_instances import concerning
from compute_ops.core.state.volume_links import attached_records
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.verified_account import VerifiedAccount


def read_recorded(access: StateAccess, kind: ResourceKind, native_id: str) -> Recorded:
    """Read one exact opaque ID of one kind under the proven account."""
    proof = require_proof(access.verify())
    return read_under(access.root, proof, ResourceId(proof.provider, native_id), kind)


def read_under(
    root: Path, proof: VerifiedAccount, identity: ResourceId, kind: ResourceKind
) -> Recorded:
    """Read one exact qualified resource of the proven account's provider."""
    if identity.provider != proof.provider:
        message = "That resource belongs to a different provider than the account"
        raise StateError(message)
    with installation(root) as tree, snapshot(tree) as db:
        verify_account(db, proof)
        require_matching_record(db, identity, kind)
        item = recorded(db, identity, kind)
        quote = None if item is None else accepted_terms(db, item)
        label = None if item is None else item.target.label
        recovery = pending_recovery(db)
        current = None if recovery is None else recovery.current
        probe = TargetCheck(identity, kind, Presence.UNKNOWN)
        progress, acked = read_progress(db, probe), awaits_absence(db, probe)
        where = (identity, kind, proof.account_id)
        unseen = concerning(db, identity, kind)
        volume = kind is ResourceKind.VOLUME
        linked = attached_records(db, identity) if volume else ()
        owed = sends_first(db, identity, kind)
        return Recorded(
            stamp(db),
            label,
            quote,
            *where,
            recovery=current,
            progress=progress,
            unseen=unseen,
            acknowledged=acked,
            attached=linked,
            sends_first=owed,
            sees_every_instance=proof.sees_every_instance,
        )


def require_unchanged(access: StateAccess, seen: Recorded) -> None:
    """Refuse a preview whose local facts changed while the provider answered."""
    if local_evidence(access.root).observed != seen.observed:
        message = "Installation changed while previewing; run the preview again"
        raise StateError(message)
