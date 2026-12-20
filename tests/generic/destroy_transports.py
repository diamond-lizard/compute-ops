#!/usr/bin/env python3
# Script a provider that records the ledger at each send, or dies as one leaves.
"""Both look at the real installation, never at a stand-in for it."""

from typing import TYPE_CHECKING

from destroy_ledger import try_outcomes
from fake_transport import ScriptedTransport

if TYPE_CHECKING:
    from destroy_support import Site
    from fake_transport import Answer

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse


class Charged(ScriptedTransport):
    """Notes the recorded tries at the moment each DELETE is sent."""

    def __init__(self, place: Site, answers: list[Answer]) -> None:
        """Remember where to read the ledger from."""
        super().__init__(answers)
        self.place = place
        self.seen: list[tuple[str, ...]] = []

    def send(self, request: HttpRequest) -> HttpResponse:
        """Read the ledger before a DELETE leaves, then answer as scripted."""
        if request.method == "DELETE":
            self.seen.append(try_outcomes(self.place))
        return super().send(request)


class Crashing(ScriptedTransport):
    """Dies as the DELETE leaves, so its outcome is never recorded."""

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer reads as scripted and die on the first DELETE."""
        if request.method == "DELETE":
            message = "killed while sending"
            raise RuntimeError(message)
        return super().send(request)
