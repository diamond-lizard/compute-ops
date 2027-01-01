#!/usr/bin/env python3
# Fail the instance quote on request and read what was noted on an error.
"""Failures are raised by fakes; nothing is patched."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Never

from destroy_resume_support import KindPort
from fake_terminal import unexpected_prompt
from fake_waiting import FakeClock, instant_waiting
from name_support import FREE_NAMES
from readiness_fakes import World, ports_for
from rent_preview_support import REQUEST
from rental_selection_market_support import Market

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.rent import rent
from compute_ops.core.rent_delivery_types import DeliveryPorts
from compute_ops.core.rent_types import Askers, RentPorts
from compute_ops.core.retry_quit_choice import Terminal
from compute_ops.core.state.deletion_types import Presence

if TYPE_CHECKING:
    import io

    from rent_preview_support import Scene

    from compute_ops.core.deletion_port import Target
    from compute_ops.core.rent_types import Preflight
    from compute_ops.providers.base.provider_quotes import Quote

FULL = "No space left on device"
CHECK = "check `compute-ops status` and the Vast console"
NOBODY = Terminal(unexpected_prompt, None, None)


def _never(*_: object) -> Never:
    message = "A stopped rent reached delivery"
    raise AssertionError(message)


def rent_stopping(
    scene: Scene, pre: Preflight, charges: Terminal, shown: io.StringIO
) -> None:
    """Rent with advance consent and delivery ports which must not be reached."""
    wait, ready = instant_waiting(FakeClock()), ports_for(World(), _never)
    args = (_never, _never, scene.lookup, wait, lambda *_: ready, ready.boot.reader)
    delivery = DeliveryPorts(*args, _never, _never, FREE_NAMES)
    consent = Confirmation(given_in_advance=True, ask=unexpected_prompt, output=shown)
    askers = Askers(consent, charges, NOBODY)
    rent(scene.access, REQUEST, RentPorts(pre, delivery, _never), askers)


class OneLive(KindPort):
    """Show instance 9 live and give no answer about anything else."""

    def observe(self, target: Target, *, inventory: bool = False) -> Presence:
        """Answer by the target alone."""
        read = (f"{inventory}", target.kind.value, target.identity.native_id)
        self.calls.append(read)
        live = target.identity.native_id == "9"
        return Presence.LIVE if live else Presence.UNKNOWN


@dataclass(slots=True)
class FailingMarket(Market):
    """Raise ``failure``, once set, in place of the instance quote."""

    failure: BaseException | None = None

    def get_quote(self, handle: str, _need: object) -> Quote:
        """Record the question, then fail or answer it."""
        quote = Market.get_quote(self, handle, _need)
        if self.failure is not None:
            raise self.failure
        return quote


def noted(error: BaseException) -> str:
    """Join everything noted on the error."""
    return "\n".join(getattr(error, "__notes__", ()))
