#!/usr/bin/env python3
# Settle one unclear volume creation through the Vast adapter over a scripted wire.
"""State and the adapter are real; the wire, the account and the answers are fakes."""

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from fake_waiting import FakeClock, instant_waiting
from listed_wire_support import answered
from operation_support import update
from settle_attempt_support import Operator, access_to, pending, status
from state_support import ACCOUNT

from compute_ops.core.settle_attempt import Request
from compute_ops.core.state.attempts import mark_unclear
from compute_ops.core.state.locks import writer
from compute_ops.core.state.volume_findings import store_named_id
from compute_ops.providers.vast.settle_flow import settle_vast_attempt

if TYPE_CHECKING:
    from pathlib import Path

    from fake_transport import Answer
    from state_fixtures import Bound

    from compute_ops.core.state.attempts import Attempt, AttemptStatus
    from compute_ops.providers.base.verified_account import VerifiedAccount


def listing(*rows: dict[str, object], **extra: object) -> Answer:
    """Answer one volume listing holding these rows."""
    return ok(json.dumps({"volumes": list(rows), **extra}))


def row(native: int, **names: str) -> dict[str, object]:
    """Describe one listed volume by its ID and whatever names it reports."""
    return {"id": native, **names}


@dataclass
class Trial:
    """One unclear volume attempt and what its release reads, asks and shows."""

    bound: Bound
    attempt: Attempt
    operator: Operator = field(default_factory=Operator)
    wire: ScriptedTransport = field(default_factory=lambda: ScriptedTransport([]))
    said: str = ""
    verified: int = 0

    def release(
        self, *answers: Answer, proofs: tuple[VerifiedAccount, ...] = ()
    ) -> str:
        """Settle over these wire answers and return what was shown."""
        self.wire = ScriptedTransport(answers)
        access, owner = access_to(self.bound, *proofs)
        ask, out = answered(self.operator)
        waiting = instant_waiting(FakeClock())
        request = Request(self.attempt.attempt_id, ask, waiting)
        try:
            settle_vast_attempt(scripted_client(self.wire), access, request)
        finally:
            self.said, self.verified = out.getvalue(), owner.calls
        return self.said

    def sent(self) -> list[tuple[str, str]]:
        """Name the method and last path part of each request sent."""
        return [
            (request.method, request.url.rstrip("/").rsplit("/", 1)[-1])
            for request in self.wire.requests
        ]

    def rival(self) -> Trial:
        """Return another run over the same attempt."""
        return Trial(self.bound, self.attempt)

    def status(self) -> AttemptStatus:
        """Read the attempt's current status."""
        return status(self.bound.root, self.attempt.attempt_id)


def trial(
    parent: Path, *, candidate: str | None = None, named: str | None = None
) -> Trial:
    """Publish a root holding one unclear volume attempt.

    It may hold a candidate, or the ID which the create reply named.
    """
    bound, attempt = pending(parent, volume=True)
    if candidate is not None:
        with writer(bound.root) as owner, update(owner) as db:
            mark_unclear(db, ACCOUNT, attempt.attempt_id, 2, candidate)
    if named is not None:
        with writer(bound.root) as owner, update(owner) as db:
            store_named_id(db, attempt.attempt_id, named)
    return Trial(bound, attempt)
