#!/usr/bin/env python3
# Carry out whole rentals against a bound disposable root and inspect the result.
"""A transport probes the writer at every send, and the root is read back after."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from fake_access import EchoTransport, access_in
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
from fake_transport import Answer, ok

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.providers.vast.rent import rent_named_offer

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from state_fixtures import ScriptedOwner

    from compute_ops.core.state.resources import Resource
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

FRESH_ANSWERS = [ok(CAPACITY), ok(offer_answer()), ok(CAPACITY), ok(MADE)]
FRESH_ANSWERS += [ok(LISTED), ok(offer_answer()), ok(CREATED)]


def writer_held(root: Path) -> bool:
    """Return whether another holder already owns the writer of a root."""
    try:
        with writer(root):
            return False
    except WriterBusyError:
        return True


class HeldTransport(EchoTransport):
    """Records, at every send, whether the writer is already held elsewhere."""

    def __init__(self, answers: Sequence[Answer], root: Path) -> None:
        """Remember which root to probe."""
        super().__init__(answers)
        self.root = root
        self.held: list[bool] = []

    def send(self, request: HttpRequest) -> HttpResponse:
        """Try to take the writer, then answer as scripted."""
        self.held.append(writer_held(self.root))
        return super().send(request)


@dataclass
class Case:
    """One rental carried out against a bound root."""

    access: StateAccess
    root: Path
    owner: ScriptedOwner
    transport: HeldTransport
    rented: Resource


def rent(parent: Path, answers: Sequence[Answer], **changes: object) -> Case:
    """Rent under agreement and return everything needed to inspect it."""
    access, bound, owner = access_in(parent)
    transport = HeldTransport([ok(offer_answer()), *answers], bound.root)
    rented = rent_named_offer(
        scripted_client(transport),
        access,
        request(**changes),
        Confirmation(given_in_advance=True),
    )
    return Case(access, bound.root, owner, transport, rented)


def fresh(parent: Path) -> Case:
    """Rent with a fresh volume first."""
    return rent(
        parent,
        FRESH_ANSWERS,
        volume_plan=FIRST,
        mount_path="/volume",
        terms=terms(volume=True),
    )
