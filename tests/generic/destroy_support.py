#!/usr/bin/env python3
# Give destruction tests a bound disposable root, its access and a plan.
"""Waiting is recorded rather than done, and confirmation is given in advance."""

import io
from dataclasses import dataclass, field
from itertools import count
from typing import TYPE_CHECKING

from fake_client import scripted_client
from shown_support import shown
from state_fixtures import ScriptedOwner, bind

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.state.deletion_types import DeleteBudget
from compute_ops.core.state_access import StateAccess
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast import destroy_flow

if TYPE_CHECKING:
    from pathlib import Path

    from fake_transport import ScriptedTransport
    from state_fixtures import Bound

    from compute_ops.core.destroy_preview import DestructionPreview


@dataclass(slots=True)
class Naps:
    """Stand in for waiting between tries, remembering how long was asked."""

    waits: list[float] = field(default_factory=list)

    def __call__(self, seconds: float) -> None:
        """Record the wait without sleeping."""
        self.waits.append(seconds)


@dataclass(frozen=True, slots=True)
class Site:
    """A published root, its caller access and the waits that were requested."""

    access: StateAccess
    bound: Bound
    naps: Naps

    def plan(self, tries: int = 2, wait: int = 5) -> destroy_flow.Plan:
        """Return the plan agreed in advance, with a budget of the given size."""
        agreed = Confirmation(given_in_advance=True, output=io.StringIO())
        return destroy_flow.Plan(agreed, DeleteBudget(tries, wait), self.naps)


def site(parent: Path) -> Site:
    """Publish a root below a parent with a proof that always verifies."""
    parent.mkdir(parents=True, exist_ok=True)
    return site_from_bound(bind(parent))


def site_from_bound(bound: Bound) -> Site:
    """Give an installed root a fresh caller proof, clock and wait recorder."""
    clock = count(1000).__next__
    access = StateAccess(bound.root, ScriptedOwner((bound.account,)), clock)
    return Site(access, bound, Naps())


def destroy_instance(
    place: Site,
    transport: ScriptedTransport,
    plan: destroy_flow.Plan | None = None,
    vast_id: int = 9,
    preview: DestructionPreview | None = None,
) -> None:
    """Destroy one instance with confirmation given in advance."""
    destroy_flow.destroy_instance_deliberately(
        scripted_client(transport),
        place.access,
        vast_id,
        shown(place, ResourceKind.INSTANCE, vast_id) if preview is None else preview,
        place.plan() if plan is None else plan,
    )


def destroy_volume(
    place: Site,
    transport: ScriptedTransport,
    vast_id: int = 11,
    plan: destroy_flow.Plan | None = None,
    preview: DestructionPreview | None = None,
) -> None:
    """Delete one volume with confirmation given in advance."""
    destroy_flow.destroy_volume_deliberately(
        scripted_client(transport),
        place.access,
        vast_id,
        shown(place, ResourceKind.VOLUME, vast_id) if preview is None else preview,
        place.plan() if plan is None else plan,
    )
