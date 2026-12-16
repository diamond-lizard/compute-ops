#!/usr/bin/env python3
# Begin a rental under one writer and keep it until the rental ends.
"""Whatever happens in the block, the execution lock is released on the way out."""

from contextlib import contextmanager
from typing import TYPE_CHECKING

from vast_engine.rental_run import RentalRun
from vast_engine.state.attempts import Attempt
from vast_engine.state.creation_request import CreateRequest
from vast_engine.state.locks import writer
from vast_engine.state.operation_write import Decision
from vast_engine.state.operations import RentalStart, begin
from vast_engine.state.pin_slots import inspect_pins
from vast_engine.state.schema import StateError
from vast_engine.state.snapshots import local_evidence

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from vast_engine.state.bindings import VerifiedAccount
    from vast_engine.state.rental import Rental
    from vast_engine.state.terms import Quote
    from vast_engine.state_access import StateAccess


@contextmanager
def begin_rental[T](
    access: StateAccess,
    proof: VerifiedAccount,
    policy: Rental,
    first: Quote,
    check: Callable[[], T],
) -> Iterator[tuple[RentalRun, T]]:
    """Begin the rental and hold W and O until the block ends, however it ends.

    ``check`` runs once the writer is held and before anything is recorded; a
    refusal from it records nothing. Whatever it returns is handed to the block.
    """
    with writer(access.root) as owner:
        checked = check()
        at = access.clock()
        stamp = local_evidence(owner.root).observed
        ask = CreateRequest(first, inspect_pins(owner.root / "active"))
        started = begin(owner, Decision(stamp, proof, at), RentalStart(policy, ask))
        if not isinstance(started, Attempt):
            message = "Expected a rental attempt"
            raise StateError(message)
        run = RentalRun(owner, proof, access.clock, started)
        try:
            yield run, checked
        finally:
            run.finish()
