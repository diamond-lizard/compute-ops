#!/usr/bin/env python3
# Read the local facts behind outstanding charges, without writing anything.
"""Last known outcome, reason, label and historical accepted rate, never current."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.bindings import account_id, verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.exposure import Rate
from compute_ops.core.state.installation import installation
from compute_ops.core.state.outstanding import Obligation, Target, outstanding
from compute_ops.core.state.recovery import require_normal
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.term_reads import accepted_terms
from compute_ops.core.state.terms import InstanceTerms
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path

    from compute_ops.core.state.terms import Quote
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.verified_account import VerifiedAccount

_LAST = (
    "SELECT d.outcome, (SELECT t.reason_code FROM delete_try t WHERE "
    "t.delete_id = d.delete_id AND t.reason_code IS NOT NULL "
    "ORDER BY t.ordinal DESC LIMIT 1) FROM deletion d WHERE d.provider = ? "
    "AND d.kind = ? AND d.native_id = ? AND d.resolved_at IS NULL "
    "ORDER BY d.changed_at DESC, d.delete_id LIMIT 1"
)


@dataclass(frozen=True, slots=True)
class Fact:
    """One outstanding target as the ledger last knew it, with its accepted rate."""

    identity: ResourceId
    kind: ResourceKind
    obligation: Obligation
    outcome: str | None
    reason: str | None
    label: str | None
    accepted: Rate | None

    @property
    def key(self) -> Target:
        """Return the exact target, qualified by provider and kind."""
        return self.identity, self.kind


@dataclass(frozen=True, slots=True)
class Local:
    """All outstanding targets, bound accounts and the revision they were read at."""

    observed: Stamp
    accounts: tuple[tuple[str, str | None], ...]
    facts: tuple[Fact, ...]


def accepted_rate(quote: Quote) -> Rate:
    """Express the accepted price in its original unit, never converted."""
    terms = quote.terms
    if isinstance(terms, InstanceTerms):
        return Rate(terms.hourly_rate, quote.currency, "hour")
    return Rate(terms.price_per_gb_month, quote.currency, "GB-month")


def _known(db: sqlite3.Connection, key: Target) -> tuple[str | None, Rate | None]:
    item = recorded(db, *key)
    if item is None:
        return None, None
    quote = accepted_terms(db, item)
    return item.target.label, None if quote is None else accepted_rate(quote)


def _fact(db: sqlite3.Connection, key: Target, duty: Obligation) -> Fact:
    row = db.execute(_LAST, (key[0].provider, key[1].value, key[0].native_id))
    outcome, reason = row.fetchone() or (None, None)
    return Fact(*key, duty, outcome, reason, *_known(db, key))


def read_local(root: Path, proof: VerifiedAccount) -> Local:
    """Read all outstanding targets in one snapshot, for the bound account.

    Refuses a pending restoration, an open rental or an unrecoverable cleanup.
    """
    with installation(root) as tree, snapshot(tree) as db:
        verify_account(db, proof)
        require_normal(db)
        found = outstanding(db)
        order = sorted(found, key=lambda k: (k[0].provider, k[1].value, k[0].native_id))
        facts = tuple(_fact(db, key, found[key]) for key in order)
        names = sorted({key[0].provider for key in found})
        accounts = tuple((name, account_id(db, name)) for name in names)
        return Local(stamp(db), accounts, facts)
