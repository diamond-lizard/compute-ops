#!/usr/bin/env python3
# Read the recorded side of the comparison from one guarded capture.
"""Only this provider's own records are compared; equal numbers elsewhere differ."""

from typing import TYPE_CHECKING

from vast_engine.identity import ResourceKind
from vast_engine.native_ids import native_number
from vast_engine.reconcile_types import ResourceView
from vast_engine.state.database import snapshot
from vast_engine.state.installation import installation
from vast_engine.state.schema import StateError
from vast_engine.state.term_reads import accepted_terms
from vast_engine.state.terms import InstanceTerms

if TYPE_CHECKING:
    import sqlite3
    from decimal import Decimal
    from pathlib import Path

    from vast_engine.state.bindings import VerifiedAccount
    from vast_engine.state.resources import Resource
    from vast_engine.state.snapshots import ReportEvidence


def require_bound(seen: ReportEvidence, proof: VerifiedAccount) -> None:
    """Refuse to compare an account with an installation bound to another one."""
    if (proof.provider, proof.account_id) not in seen.bindings:
        message = "Account binding mismatch; verify credentials and state directory"
        raise StateError(message)


def _rate(db: sqlite3.Connection, item: Resource) -> Decimal | None:
    """Return the accepted hourly rate, None for a volume or manual record."""
    if item.target.kind is not ResourceKind.INSTANCE:
        return None
    quote = accepted_terms(db, item)
    terms = None if quote is None else quote.terms
    return terms.hourly_rate if isinstance(terms, InstanceTerms) else None


def recorded_views(
    root: Path, seen: ReportEvidence, provider: str
) -> tuple[ResourceView, ...]:
    """Return what this provider's records claim, with accepted rates attached.

    A recorded native ID that is not a whole number is a damaged record and is
    refused (``NativeIdError``), never reported as having no number. The
    records are the capture's own; the accepted terms are immutable, so
    reading them in a second short snapshot cannot disagree with it.
    """
    items = [
        r for r in seen.inventory.resources if r.target.identity.provider == provider
    ]
    with installation(root) as tree, snapshot(tree) as db:
        return tuple(
            ResourceView(
                item.target.kind.value,
                item.target.label,
                native_number(item.target.identity.native_id),
                None,
                _rate(db, item),
            )
            for item in items
        )
