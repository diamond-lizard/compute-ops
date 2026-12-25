#!/usr/bin/env python3
# Script an unclear create listed under an altered label, and answer its questions.
"""Real state and the Vast adapter; only the wire, ssh and the answers are fakes."""

import io
from typing import TYPE_CHECKING

from fake_terminal import FakeTerminal, unexpected_prompt
from fake_transport import lost_connection
from fake_waiting import instant_waiting
from rent_lifecycle_support import rows
from rental_selection_terms_support import ASK
from settle_attempt_support import Operator, access_to
from vast_rental_wire_support import Wire

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.rent_types import Askers, RentRequest, RentResult
from compute_ops.core.retry_quit_choice import Terminal
from compute_ops.core.settle_attempt import Request
from compute_ops.providers.vast.rental_adapter import rent_vast
from compute_ops.providers.vast.settle_flow import settle_vast_attempt

if TYPE_CHECKING:
    from collections.abc import Callable

    from vast_rental_adapter_support import Rig

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

PRICE = 0.42


class Altered(Wire):
    """The create lands under another label and its reply is lost."""

    def __init__(self, alter: Callable[[str], str | None]) -> None:
        """Alter the label of whatever the one create makes."""
        super().__init__()
        self.alter = alter
        self.reply = lost_connection()

    def made(self, request: HttpRequest) -> HttpResponse:
        """Store the altered label before the reply is lost."""
        try:
            return super().made(request)
        finally:
            self._relabel()

    def _relabel(self) -> None:
        if self.record is not None:
            self.record["label"] = self.alter(str(self.record["label"]))
            self.record["dph_total"] = PRICE

    def label(self) -> object:
        """Return the label the instance is listed with."""
        assert self.record is not None
        return self.record["label"]


def answered(ask: Callable[[str], str]) -> tuple[Confirmation, io.StringIO]:
    """Return a confirmation at a pretend terminal and what it will show."""
    shown = io.StringIO()
    stream = FakeTerminal()
    return Confirmation(ask=ask, output=shown, input_stream=stream), shown


def rented(rig: Rig, retry: str, shown: io.StringIO) -> RentResult:
    """Accept the first preview, decline any later one and answer retry-or-quit."""
    replies = iter(["yes", "no"])
    said = Confirmation(
        ask=lambda _: next(replies), output=shown, input_stream=FakeTerminal()
    )
    charges = Terminal(unexpected_prompt, None, FakeTerminal())
    asked = Terminal(lambda _: retry, shown, FakeTerminal())
    request = RentRequest(ASK, instant_waiting(rig.clock), 1)
    askers = Askers(said, charges, asked)
    return rent_vast(rig.wiring(), rig.access, request, askers)


def forget(rig: Rig, operator: Operator) -> str:
    """Release the one attempt through the Vast session; return what was shown."""
    ((attempt,),) = rows(rig.access.root, "SELECT attempt_id FROM attempt")
    access, _ = access_to(rig.bound)
    ask, out = answered(operator)
    request = Request(str(attempt), ask, instant_waiting(rig.clock))
    settle_vast_attempt(rig.client, access, request)
    return out.getvalue()
