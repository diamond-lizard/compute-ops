#!/usr/bin/env python3
# Start one real running rental for tests of a single creation call, with make pytest.
"""The rental owner holds its writer and operation for the whole block."""

import json
from contextlib import contextmanager
from dataclasses import replace
from typing import TYPE_CHECKING

from attempt_support import FRESH, INSTANCE, POLICY, VOLUME
from fake_access import LABEL, EchoTransport, access_in, reopened
from fake_transport import ok
from state_fixtures import viewed

from vast_engine.labels import TOOL_IDENTIFIER
from vast_engine.rental_start import begin_rental
from vast_engine.state.attempts import read_attempt

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence
    from pathlib import Path

    from fake_transport import Answer
    from state_fixtures import Bound

    from vast_engine.http_types import HttpRequest, HttpResponse
    from vast_engine.rental_run import RentalRun
    from vast_engine.state.attempts import AttemptStatus
    from vast_engine.state.rental import Rental
    from vast_engine.state.terms import Quote

SHAPE = {"image": "pytorch/pytorch:2.4.1", "disk": 64}
EMPTY = ok('{"instances": [], "next_token": null}')
MINE = {"id": 4242, "label": LABEL}
OURS = replace(POLICY, prefix=TOOL_IDENTIFIER)
FRESH_OURS = replace(FRESH, prefix=TOOL_IDENTIFIER)


@contextmanager
def started(parent: Path, policy: Rental = OURS) -> Iterator[tuple[RentalRun, Bound]]:
    """Begin a rental whose first dispatch is its volume only when fresh."""
    access, bound, _ = access_in(parent)
    first = first_for(policy)
    with begin_rental(access, bound.account, policy, first, lambda: None) as (run, _):
        yield run, bound


def listing(*entries: dict[str, object]) -> Answer:
    """Return an instance listing, with the label of the attempt filled in."""
    return ok(json.dumps({"instances": list(entries), "next_token": None}))


def first_for(policy: Rental) -> Quote:
    """Return the quote a rental under this policy begins with."""
    return VOLUME if policy is FRESH_OURS else INSTANCE


@contextmanager
def again(bound: Bound) -> Iterator[RentalRun]:
    """Try to begin another instance rental on an already used root."""
    root = reopened(bound)
    with begin_rental(root, bound.account, OURS, INSTANCE, lambda: None) as (run, _):
        yield run


def status_of(bound: Bound, attempt_id: str) -> AttemptStatus:
    """Read an attempt's durable status from a fresh snapshot."""
    with viewed(bound.root) as db:
        return read_attempt(db, attempt_id).status


class Probed(EchoTransport):
    """Runs one check on the first request, before anything is answered."""

    def __init__(self, answers: Sequence[Answer], check: Callable[[], None]) -> None:
        """Keep the check to run once."""
        super().__init__(answers)
        self.check: Callable[[], None] | None = check

    def send(self, request: HttpRequest) -> HttpResponse:
        """Run the pending check, then answer as scripted."""
        if self.check is not None:
            check, self.check = self.check, None
            check()
        return super().send(request)
