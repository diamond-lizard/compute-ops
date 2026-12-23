#!/usr/bin/env python3
# Imported by the library tests: sessions over real state and a scripted wire.
"""Only the provider wire, the account owner and the people are scripted."""

import io
from typing import TYPE_CHECKING

from destroy_answers import EMPTY, UNLISTED
from fake_client import scripted_client
from fake_terminal import FakeTerminal, unexpected_prompt
from fake_transport import ScriptedTransport
from fake_waiting import instant_waiting
from restore_install_script import clock

from compute_ops.api import LocalState, VastSession
from compute_ops.api_inputs import KeygenReader, RentalTools
from compute_ops.api_interaction import Askers, Confirmation, Terminal

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from destroy_support import Site
    from fake_transport import Answer
    from vast_rental_adapter_support import Rig

    from compute_ops import VerifiedAccount
    from compute_ops.maintenance import FindingsPrompt
    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse


class Listings:
    """Answer any number of inventory reads with an empty account."""

    def send(self, request: HttpRequest) -> HttpResponse:
        """Return the empty listing of the kind asked for."""
        return UNLISTED if "volumes" in request.url else EMPTY


class Declines:
    """Accept no finding, so a recovery stays pending."""

    def findings(self, prompt: FindingsPrompt) -> bool:
        """Refuse whatever is shown."""
        del prompt
        return False


def empty_account(root: Path, proof: VerifiedAccount | None) -> VastSession:
    """Open a session over an empty account with the given owner proof."""
    local = LocalState(root, clock())
    return VastSession(scripted_client(Listings()), lambda _: proof, local)


def session_at(place: Site, *answers: Answer) -> tuple[VastSession, ScriptedTransport]:
    """Open a session on an installed site, answering the wire from a script."""
    wire = ScriptedTransport(list(answers))
    local = LocalState(place.access.root, place.access.clock)
    account = place.bound.account
    return VastSession(scripted_client(wire), lambda _: account, local), wire


def rig_session(rig: Rig) -> VastSession:
    """Open a session over the rental rig's wire, verifier and state."""
    local = LocalState(rig.access.root, rig.access.clock)
    return VastSession(rig.client, rig.owner, local, instance_creation=True)


def rig_tools(rig: Rig, key_path: Path) -> RentalTools:
    """Give a rental the rig's key, instant pacing and fake ssh."""
    waiting = instant_waiting(rig.clock)
    return RentalTools(
        key_path, lambda: rig.key, waiting, rig.ssh, KeygenReader(rig.ssh)
    )


def askers(consent: Callable[[str], str]) -> Askers:
    """Answer consent from a terminal; the other two questions must not arise."""
    said = Confirmation(ask=consent, output=io.StringIO(), input_stream=FakeTerminal())
    other = Terminal(unexpected_prompt, io.StringIO(), FakeTerminal())
    return Askers(said, other, other)


def answering(reply: str) -> Confirmation:
    """Return a confirmation answered ``reply`` at a terminal."""
    return Confirmation(
        ask=lambda _: reply, output=io.StringIO(), input_stream=FakeTerminal()
    )
