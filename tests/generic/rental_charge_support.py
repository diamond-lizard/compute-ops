#!/usr/bin/env python3
# Strand real outstanding deletions and assess them through a scripted port.
"""Disposable installed state; the provider is a behavioural fake with no sends."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from attempt_support import INSTANCE as QUOTE
from attempt_support import POLICY
from destroy_resume_support import INSTANCE, VOLUME, KindPort, resume, strand
from port_script_support import Surveys
from port_support import at
from state_fixtures import committed

from compute_ops.core.destroy_resume_results import Resolved, Status
from compute_ops.core.rental_charge_review import Request, assess
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from destroy_support import Site
    from state_fixtures import Bound

    from compute_ops.core.deletion_port import DeletionPort, Sent
    from compute_ops.core.deletion_port import Target as Goal
    from compute_ops.core.destroy_resume_results import Resolver
    from compute_ops.core.rental_charge_observe import Reader
    from compute_ops.core.rental_charge_review import Assessment
    from compute_ops.core.state.exposure import Rate
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.providers.base.verified_account import VerifiedAccount


def resolving(
    place: Site, port: DeletionPort, proof: VerifiedAccount | None = None
) -> Resolver:
    """Resolve the one provider with a proof; expected failures are the port's."""
    return {"vast": Resolved(port, proof or place.bound.account, (RuntimeError,))}.get


def request(place: Site, resolve: Resolver, prices: Reader | None = None) -> Request:
    """Describe the rental about to be admitted, with the site's own access."""
    return Request(place.access, resolve, POLICY, QUOTE, prices)


def assessed(
    place: Site, resolve: Resolver, prices: Reader | None = None
) -> Assessment:
    """Assess under a freshly borrowed writer."""
    with writer(place.access.root) as owner:
        return assess(owner, request(place, resolve, prices))


def down(_: Goal) -> Rate:
    """Fail the way an unavailable live price does."""
    raise RuntimeError


def exhaust(place: Site, goal: Goal) -> None:
    """Leave one exhausted deletion: its only try was consumed before sending."""
    strand(place, goal, tries=1, before=True)
    (done,) = resume(place, KindPort([Presence.LIVE]))
    assert done.status is Status.EXHAUSTED


def pair(place: Site) -> KindPort:
    """Strand an exhausted instance 9 and a pending volume 11; script live, unknown."""
    exhaust(place, at("9", INSTANCE))
    strand(place, at("11", VOLUME), tries=3)
    return KindPort([Presence.LIVE, Presence.UNKNOWN])


def scene(place: Site, prices: Reader | None = None) -> Assessment:
    """Assess a live exhausted instance beside an unknown pending volume."""
    return assessed(place, resolving(place, pair(place)), prices)


@dataclass(slots=True)
class Racing(Surveys):
    """A port whose first read lands a local write, as a concurrent process would."""

    inner: KindPort
    owner: WriterLock
    bound: Bound
    done: bool = False

    def observe(self, goal: Goal, *, inventory: bool = False) -> Presence:
        """Answer from the script, then advance the installation revision once."""
        seen = self.inner.observe(goal, inventory=inventory)
        if self.done:
            return seen
        self.done = True
        with committed(self.owner, self.bound.account) as db:
            db.execute("UPDATE installation SET revision = revision")
        return seen

    def send(self, goal: Goal) -> Sent:
        """Delegate; the assessment under test must never reach this."""
        return self.inner.send(goal)
