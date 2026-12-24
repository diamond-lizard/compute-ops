#!/usr/bin/env python3
# Assess outstanding charges after recovery, under the writer the caller borrows.
"""Settle proven absences locally; everything else is shown, never waived."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core import rental_charge_observe as watch
from compute_ops.core.destroy_disposal import dispose_pin
from compute_ops.core.rental_charge_unsettled import judged, require_not_resumable
from compute_ops.core.state.bindings import require_proof
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.exposure import ExposureScope
from compute_ops.core.state.operation_effects import Absence
from compute_ops.core.state.operation_handoff import settle
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.rental_charge_facts import read_local
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from compute_ops.core.destroy_resume_results import Resolver
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.outstanding import Target
    from compute_ops.core.state.rental import Rental
    from compute_ops.core.state.terms import Quote
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class Request:
    """Access, provider resolver, live-rate reader and the rental to be admitted."""

    access: StateAccess
    resolve: Resolver
    policy: Rental
    quote: Quote
    prices: watch.Reader | None = None


@dataclass(frozen=True, slots=True)
class Assessment:
    """What remains outstanding, in order, and the exact scope an answer covers."""

    scope: ExposureScope
    items: tuple[watch.Seen, ...]
    others: tuple[VerifiedAccount, ...]
    access: StateAccess


def _same(seen: Stamp, expected: Stamp) -> None:
    if seen != expected:
        message = "Local state changed while the provider was read; assess again"
        raise StateError(message)


def _settle_gone(owner: WriterLock, req: Request, seen: tuple[watch.Seen, ...]) -> None:
    """Close only proven absences locally: no send, no forget, no new work."""
    for item in seen:
        if item.presence is not Presence.ABSENT or item.proof is None:
            continue
        gone = TargetCheck(item.fact.identity, item.fact.kind, Presence.ABSENT)
        stamp = local_evidence(owner.root).observed
        decision = Decision(stamp, item.proof, req.access.clock())
        settle(owner, decision, Absence(gone))
        dispose_pin(owner, item.proof, gone.identity, gone.kind, decision.at)


def assess(owner: WriterLock, req: Request) -> Assessment:
    """Observe targets, settle vanished ones and describe the rest, as bound."""
    root = req.access.root
    owner.require_root(root)
    owner.activity.require_idle()
    before = local_evidence(root).observed
    proof = require_proof(req.access.verify())
    _same(local_evidence(root).observed, before)
    seen: dict[Target, watch.Seen] = {}
    while True:
        local = read_local(root, proof)
        fresh = tuple(fact for fact in local.facts if fact.key not in seen)
        if not fresh:
            items = tuple(seen[fact.key] for fact in local.facts)
            shown = frozenset(watch.exposure(item) for item in items)
            proofs = {i.proof.provider: i.proof for i in items if i.proof is not None}
            proofs.pop(proof.provider, None)
            where = (proof.provider, proof.account_id, req.policy, req.quote)
            scope = ExposureScope(local.observed, *where, shown)
            others = tuple(proofs[name] for name in sorted(proofs))
            return Assessment(scope, items, others, req.access)
        batch = watch.observe_facts(req.resolve, local, fresh, req.prices)
        _same(local_evidence(root).observed, local.observed)
        batch = judged(owner.root, batch, req.resolve)
        require_not_resumable(batch)
        seen.update((item.fact.key, item) for item in batch)
        _settle_gone(owner, req, batch)
