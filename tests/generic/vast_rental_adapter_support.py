#!/usr/bin/env python3
# Rent one Vast instance end to end on real state; only the wire and ssh are fakes.
"""A rig wires scripted HTTP, a fake ssh runner and a verifier tests can change."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from fake_access import access_in
from fake_client import scripted_client
from fake_openssh import FakeOpenSsh
from fake_terminal import FakeTerminal, unexpected_prompt
from fake_waiting import FakeClock, instant_waiting
from rental_selection_terms_support import ASK
from vast_rental_wire_support import PUBKEY, Wire

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.rent_types import Askers, RentRequest, RentResult
from compute_ops.core.retry_quit_choice import Terminal
from compute_ops.core.ssh_fingerprints import KeygenReader
from compute_ops.providers.vast.rental_adapter import VastRentalWiring, rent_vast

if TYPE_CHECKING:
    from collections.abc import Callable

    from state_fixtures import Bound

    from compute_ops.core.rental_selection_types import RentalSelection
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.vast_client import VastClient

type Change = Callable[[Rig], object] | None


def _consent(rig: Rig, change: Change) -> Callable[[str], str]:
    def ask(_: str) -> str:
        if change is not None:
            change(rig)
        return "yes"

    return ask


@dataclass(slots=True)
class Owner:
    """The injected live verifier: one scripted answer, and a count of asks."""

    account: VerifiedAccount | None
    clients: list[VastClient] = field(default_factory=list)

    def __call__(self, client: VastClient) -> VerifiedAccount | None:
        """Remember which client was asked, then give the scripted proof."""
        self.clients.append(client)
        return self.account


@dataclass(slots=True)
class Rig:
    """A real bound root with scripted Vast HTTP and a fake ssh runner."""

    parent: Path
    wire: Wire = field(default_factory=Wire)
    ssh: FakeOpenSsh = field(default_factory=FakeOpenSsh)
    clock: FakeClock = field(default_factory=FakeClock)
    key: str = PUBKEY
    access: StateAccess = field(init=False)
    bound: Bound = field(init=False)
    owner: Owner = field(init=False)
    client: VastClient = field(init=False)

    def __post_init__(self) -> None:
        """Publish the installation and bind its account to the verifier."""
        self.access, self.bound, _ = access_in(self.parent)
        self.owner, self.client = Owner(self.bound.account), scripted_client(self.wire)

    def wiring(self) -> VastRentalWiring:
        """Wire the borrowed client, the verifier, the clock and the fake ssh."""
        return VastRentalWiring(
            self.client,
            self.owner,
            lambda: self.key,
            Path("/keys/vast"),
            instant_waiting(self.clock),
            self.ssh,
            KeygenReader(self.ssh),
            instance_creation=True,
        )

    def rent(self, named: RentalSelection = ASK, change: Change = None) -> RentResult:
        """Rent; with ``change`` consent is asked and the change lands just after."""
        said = Confirmation(
            given_in_advance=change is None,
            ask=_consent(self, change),
            input_stream=FakeTerminal(),
        )
        stop = Terminal(unexpected_prompt, None, FakeTerminal())
        request = RentRequest(named, instant_waiting(self.clock), 1)
        return rent_vast(self.wiring(), self.access, request, Askers(said, stop, stop))
