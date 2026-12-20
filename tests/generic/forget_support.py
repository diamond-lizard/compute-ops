#!/usr/bin/env python3
# Run one forget against a scripted provider and a disposable root.
"""Confirmation is given in advance unless a test says otherwise."""

import io
from typing import TYPE_CHECKING

from fake_client import scripted_client
from fake_terminal import FakeTerminal
from fake_transport import ScriptedTransport

from compute_ops.core.confirmation import Confirmation
from compute_ops.providers.vast.forget_flow import forget_record

if TYPE_CHECKING:
    from collections.abc import Callable

    from destroy_support import Site
    from fake_transport import Answer

    from compute_ops.providers.base.identity import ResourceKind


def agreed() -> Confirmation:
    """Return a confirmation already given in advance."""
    return Confirmation(given_in_advance=True, output=io.StringIO())


def answered(during: Callable[[], None] | None = None) -> Confirmation:
    """Return a confirmation answered "yes" at a terminal, after ``during`` ran."""

    def answer(_: str) -> str:
        if during is not None:
            during()
        return "yes"

    return Confirmation(ask=answer, output=io.StringIO(), input_stream=FakeTerminal())


class Tripwire(io.StringIO):
    """An output stream that runs something, once, when the summary is shown."""

    def __init__(self, trip: Callable[[], None]) -> None:
        """Remember what to run."""
        super().__init__()
        self.trip: Callable[[], None] | None = trip

    def write(self, text: str, /) -> int:
        """Run the callback the first time, then keep the text."""
        trip, self.trip = self.trip, None
        if trip is not None:
            trip()
        return super().write(text)


def silent() -> Confirmation:
    """Return a confirmation with nobody to ask, showing its summary nowhere."""
    return Confirmation(output=io.StringIO())


def forget(
    place: Site,
    kind: ResourceKind,
    vast_id: int,
    *answers: Answer,
    confirmation: Confirmation | None = None,
) -> list[str]:
    """Forget one kind and number against a scripted provider."""
    return forget_record(
        scripted_client(ScriptedTransport(list(answers))),
        place.access,
        kind,
        vast_id,
        agreed() if confirmation is None else confirmation,
    )
