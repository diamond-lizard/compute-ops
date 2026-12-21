#!/usr/bin/env python3
# Observe each outstanding target outside SQL, on its own verified account.
"""An untrusted or unreadable provider leaves a target unknown, never gone."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import what
from compute_ops.core.destroy_resume_target import look
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.exposure import Exposure
from compute_ops.core.state.outstanding import Obligation
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.destroy_resume_results import Resolved, Resolver
    from compute_ops.core.state.exposure import Rate
    from compute_ops.core.state.rental_charge_facts import Fact, Local
    from compute_ops.providers.base.verified_account import VerifiedAccount

type Reader = Callable[[Target], Rate | None]


@dataclass(frozen=True, slots=True)
class Seen:
    """One target, what a complete listing said, its live rate and the proof."""

    fact: Fact
    presence: Presence
    rate: Rate | None
    proof: VerifiedAccount | None


def trusted(resolve: Resolver, local: Local, provider: str) -> Resolved | None:
    """Resolve now; None unless its proof is the account bound to the state."""
    found = resolve(provider)
    if found is None:
        return None
    proof = found.proof
    bound = dict(local.accounts).get(provider)
    return found if (proof.provider, proof.account_id) == (provider, bound) else None


def _read(
    port: Resolved, goal: Target, prices: Reader | None
) -> tuple[Presence, Rate | None]:
    """List the target; only a live one is priced, and a failure is unknown."""
    presence = look(port, goal)
    if presence is not Presence.LIVE or prices is None:
        return presence, None
    try:
        return presence, prices(goal)
    except port.refusals:
        return presence, None


def observe_facts(
    resolve: Resolver, local: Local, facts: tuple[Fact, ...], prices: Reader | None
) -> tuple[Seen, ...]:
    """Read each target through a complete listing; send nothing, change nothing.

    Each provider is resolved once. Without a trusted account the target is
    unknown, and an expected provider failure is unknown too. The accepted
    rate is history; only the reader supplies a current one.
    """
    names = {fact.identity.provider for fact in facts}
    ports = {name: trusted(resolve, local, name) for name in names}
    seen: list[Seen] = []
    for fact in facts:
        port = ports[fact.identity.provider]
        if port is None:
            seen.append(Seen(fact, Presence.UNKNOWN, None, None))
        else:
            goal = Target(fact.identity, fact.kind)
            seen.append(Seen(fact, *_read(port, goal, prices), port.proof))
    return tuple(seen)


def require_not_resumable(seen: tuple[Seen, ...]) -> None:
    """Refuse a live target with a pending deletion; recovery owns it."""
    for item in seen:
        if item.presence is Presence.LIVE and item.fact.obligation is Obligation.RESUME:
            target = Target(item.fact.identity, item.fact.kind)
            message = f"Resume the pending deletion of live {what(target)} first"
            raise StateError(message)


def exposure(item: Seen) -> Exposure:
    """Turn evidence into exposure; an unverified account refuses."""
    fact = item.fact
    target = what(Target(fact.identity, fact.kind))
    if item.proof is None:
        message = f"Verify the account of {target}: its charges could not be assessed"
        raise StateError(message)
    return Exposure(fact.identity, fact.kind, item.presence, item.rate)
