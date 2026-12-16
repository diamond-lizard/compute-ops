#!/usr/bin/env python3
# Read, without writing, what the local state says about one resource to preview.
"""A guarded snapshot, then a recheck once the provider has been asked."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vast_engine.identity import ResourceId
from vast_engine.native_ids import native_text
from vast_engine.state.bindings import require_proof, verify_account
from vast_engine.state.database import snapshot
from vast_engine.state.deletion_types import Presence, TargetCheck
from vast_engine.state.deletions import pending_for
from vast_engine.state.installation import installation
from vast_engine.state.recovery import pending_recovery
from vast_engine.state.resources import recorded
from vast_engine.state.schema import StateError
from vast_engine.state.snapshots import local_evidence
from vast_engine.state.term_reads import accepted_terms
from vast_engine.state.terms import InstanceTerms
from vast_engine.state.transactions import stamp

if TYPE_CHECKING:
    from decimal import Decimal
    from pathlib import Path

    from vast_engine.identity import ResourceKind
    from vast_engine.state.bindings import VerifiedAccount
    from vast_engine.state.terms import Quote
    from vast_engine.state.transactions import Stamp
    from vast_engine.state_access import StateAccess


@dataclass(frozen=True, slots=True)
class Recorded:
    """The label, accepted quote, pending deletion and recovery on record.

    The recovery is the pending restoration recovery's current stamp, read in
    the same guarded snapshot as ``observed``, or None when none is pending.
    ``pending_deletion`` says whether an unsettled deletion is recorded for
    the target.
    """

    observed: Stamp
    label: str | None
    quote: Quote | None
    recovery: Stamp | None = None
    pending_deletion: bool = False

    def facts(self) -> tuple[str | None, Quote | None, bool]:
        """Return what a preview showed, apart from where it was read."""
        return self.label, self.quote, self.pending_deletion

    @property
    def hourly_rate(self) -> Decimal | None:
        """Return the accepted hourly price exactly as recorded, if there is one."""
        if self.quote is None or not isinstance(self.quote.terms, InstanceTerms):
            return None
        return self.quote.terms.hourly_rate


def read_recorded(access: StateAccess, kind: ResourceKind, vast_id: int) -> Recorded:
    """Read one exact qualified resource under the proven account."""
    proof = require_proof(access.verify())
    return read_under(access.root, proof, kind, vast_id)


def read_under(
    root: Path, proof: VerifiedAccount, kind: ResourceKind, vast_id: int
) -> Recorded:
    """Read one exact qualified resource in one guarded snapshot of a root."""
    identity = ResourceId(proof.provider, native_text(vast_id))
    with installation(root) as tree, snapshot(tree) as db:
        verify_account(db, proof)
        item = recorded(db, identity, kind)
        quote = None if item is None else accepted_terms(db, item)
        label = None if item is None else item.target.label
        recovery = pending_recovery(db)
        current = None if recovery is None else recovery.current
        probe = TargetCheck(identity, kind, Presence.UNKNOWN)
        pending = pending_for(db, probe) is not None
        return Recorded(stamp(db), label, quote, current, pending)


def require_unchanged(access: StateAccess, seen: Recorded) -> None:
    """Refuse a preview whose local facts changed while the provider answered."""
    if local_evidence(access.root).observed != seen.observed:
        message = "Installation changed while previewing; run the preview again"
        raise StateError(message)
