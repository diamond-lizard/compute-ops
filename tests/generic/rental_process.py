#!/usr/bin/env python3
# Run a real fresh-volume rental in a child that pauses at a named boundary.
"""The parent kills the paused child; nothing is patched, only injected."""

import io
from typing import TYPE_CHECKING, Final

from fake_access import EchoTransport, Ticks
from fake_client import scripted_client
from fake_rental import (
    CAPACITY,
    CREATED,
    FIRST,
    LISTED,
    MADE,
    offer_answer,
    request,
    terms,
)
from fake_transport import ok
from state_fixtures import ScriptedOwner

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.state_access import StateAccess
from compute_ops.providers.vast.rent import rent_named_offer

if TYPE_CHECKING:
    from multiprocessing.connection import Connection
    from pathlib import Path

    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

# Requests: offer, capacity, capacity again, volume create, volume lookup,
# offer again, instance create.
STOPS: Final = {"volume-sent": 5, "instance-sent": 7}
DISPATCH_CLOCK: Final = 3
HOLD_SECONDS: Final = 60


class Pausing(EchoTransport):
    """Pauses before answering one numbered request, until it is killed."""

    def __init__(self, stop: str, pipe: Connection) -> None:
        """Script the whole fresh rental, pausing at the named request."""
        answers = [
            ok(offer_answer()),
            ok(CAPACITY),
            ok(offer_answer()),
            ok(CAPACITY),
            ok(MADE),
            ok(LISTED),
            ok(offer_answer()),
            ok(CREATED),
        ]
        super().__init__(answers)
        self.stop, self.pipe = STOPS.get(stop), pipe

    def send(self, request: HttpRequest) -> HttpResponse:
        """Announce the pause and wait to be killed on the chosen request."""
        if len(self.requests) == self.stop:
            self.pipe.send_bytes(b"paused")
            self.pipe.poll(HOLD_SECONDS)
        return super().send(request)


class PausingClock(Ticks):
    """Pauses on the reading taken just before the instance is dispatched."""

    def __init__(self, pipe: Connection, *, hold: bool) -> None:
        """Remember whether to pause."""
        super().__init__()
        self.pipe, self.hold, self.readings = pipe, hold, 0

    def __call__(self) -> int:
        """Count the reading, pausing on the dispatch one when asked."""
        self.readings += 1
        if self.hold and self.readings == DISPATCH_CLOCK:
            self.pipe.send_bytes(b"paused")
            self.pipe.poll(HOLD_SECONDS)
        return super().__call__()


def rent_until(
    root: Path, account: VerifiedAccount, stop: str, pipe: Connection
) -> None:
    """Rent with a fresh volume, pausing at the named boundary."""
    clock = PausingClock(pipe, hold=stop == "volume-confirmed")
    access = StateAccess(root, ScriptedOwner((account,)), clock)
    rent_named_offer(
        scripted_client(Pausing(stop, pipe)),
        access,
        request(volume_plan=FIRST, mount_path="/volume", terms=terms(volume=True)),
        Confirmation(given_in_advance=True, output=io.StringIO()),
    )
