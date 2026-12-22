#!/usr/bin/env python3
# Read, without writing, what the local state says about one resource to preview.
"""A guarded snapshot, then a recheck once the provider has been asked."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.destroy_recovery_preview import read_progress
from compute_ops.core.state.bindings import require_proof, verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.installation import installation
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.state.term_reads import accepted_terms
from compute_ops.core.state.terms import InstanceTerms
from compute_ops.core.state.transactions import stamp
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from decimal import Decimal
    from pathlib import Path

    from compute_ops.core.destroy_recovery_preview import Progress
    from compute_ops.core.state.terms import Quote
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.identity import ResourceKind
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class Recorded:
    """The label, accepted quote, pending deletion and recovery on record.

    ``identity``, ``kind`` and ``account_id`` name the exact target and verified
    account the read was made for, so an answer to it authorises nothing else.
    ``recovery`` is the pending restoration recovery's current stamp, read with
    ``observed``, or None; ``progress`` is the pending deletion's spent budget.
    """

    observed: Stamp
    label: str | None
    quote: Quote | None
    identity: ResourceId
    kind: ResourceKind
    account_id: str
    recovery: Stamp | None = None
    progress: Progress | None = None

    def facts(self) -> tuple[str | None, Quote | None, Progress | None]:
        """Return what a preview showed, apart from where it was read."""
        return self.label, self.quote, self.progress

    @property
    def pending_deletion(self) -> bool:
        """Return whether a deletion is pending for the exact target."""
        return self.progress is not None

    @property
    def hourly_rate(self) -> Decimal | None:
        """Return the accepted hourly price exactly as recorded, if there is one."""
        if self.quote is None or not isinstance(self.quote.terms, InstanceTerms):
            return None
        return self.quote.terms.hourly_rate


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
        item = recorded(db, identity, kind)
        quote = None if item is None else accepted_terms(db, item)
        label = None if item is None else item.target.label
        recovery = pending_recovery(db)
        current = None if recovery is None else recovery.current
        progress = read_progress(db, TargetCheck(identity, kind, Presence.UNKNOWN))
        where = (identity, kind, proof.account_id)
        return Recorded(stamp(db), label, quote, *where, current, progress)


def require_unchanged(access: StateAccess, seen: Recorded) -> None:
    """Refuse a preview whose local facts changed while the provider answered."""
    if local_evidence(access.root).observed != seen.observed:
        message = "Installation changed while previewing; run the preview again"
        raise StateError(message)
