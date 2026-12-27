#!/usr/bin/env python3
# Build real disposable rent scenes: real state and writer, scripted providers.
"""Only providers are fakes; the state, the writer and the locks are real."""

from dataclasses import dataclass, field
from decimal import Decimal
from itertools import count
from typing import TYPE_CHECKING

from create_attempt_support import Lookup, waiting
from destroy_resume_support import INSTANCE as KIND
from destroy_resume_support import KindPort
from port_support import at
from rental_charge_support import exhaust
from rental_later_recovery_support import Port, lines
from rental_selection_market_support import Market, selection_ports
from rental_selection_terms_support import ASK
from returned_listing_support import Listing

from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.rent_preview import prepare
from compute_ops.core.rent_types import Preflight, RentRequest
from compute_ops.core.rental_recovery_ports import Adapter, Ports
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.exposure import Rate
from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.core.state_access import StateAccess
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site
    from rental_selection_terms_support import FakeVolumes
    from state_fixtures import Bound

    from compute_ops.core.rent_preview import Preview
    from compute_ops.core.rent_types import RentResult
    from compute_ops.providers.base.verified_account import VerifiedAccount

REQUEST = RentRequest(ASK, waiting()[0], 1)


def held(root: Path) -> bool:
    """Return whether another holder owns the writer of the root right now."""
    try:
        with writer(root):
            return False
    except WriterBusyError:
        return True


@dataclass
class Scene:
    """A bound root with scripted providers; ``price`` may change at any time."""

    access: StateAccess
    account: VerifiedAccount
    market: Market = field(default_factory=Market)
    volumes: FakeVolumes | None = None
    port: KindPort = field(default_factory=lambda: KindPort([Presence.UNKNOWN]))
    lookup: Lookup = field(default_factory=lambda: Lookup([CompleteNegative()]))
    price: Decimal = Decimal("0.5")
    listing: Listing = field(default_factory=Listing)

    def preflight(self) -> Preflight:
        """Wire every pre-spend boundary to this scene's fakes."""
        adapter = Adapter(Resolved(Port(), self.account), self.lookup)
        recovery = Ports(lambda _: adapter, lines, lambda _: None)
        resolve = {"vast": Resolved(self.port, self.account)}.get
        selection = selection_ports(self.market, self.volumes)
        prices = lambda _: Rate(self.price, "USD", "hour")  # noqa: E731
        sleep = lambda _: None  # noqa: E731
        programs = lambda: None  # noqa: E731
        return Preflight(
            selection, resolve, recovery, self.listing, programs, prices, sleep
        )


def reopened(bound: Bound, answer: object = None) -> Scene:
    """Open a used root as a later process would, with one scripted label lookup."""
    access = StateAccess(bound.root, lambda: bound.account, count(100).__next__)
    scene = Scene(access, bound.account)
    scene.lookup = Lookup([answer or CompleteNegative()])  # type: ignore[list-item]
    return scene


def survivor(place: Site) -> Scene:
    """Leave one live, exhausted instance 9 behind, as earlier work did."""
    exhaust(place, at("9", KIND))
    return Scene(place.access, place.bound.account, port=KindPort([Presence.LIVE]))


def preview(scene: Scene, request: RentRequest = REQUEST) -> Preview | RentResult:
    """Prepare under a fresh writer, exactly as the first pass of a rent does."""
    with writer(scene.access.root) as owner:
        return prepare(owner, scene.access, request, scene.preflight())
