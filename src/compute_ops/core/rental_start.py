#!/usr/bin/env python3
# Begin a rental under one writer and keep it until the rental ends.
"""Whatever happens in the block, the execution lock is released on the way out."""

from contextlib import contextmanager
from typing import TYPE_CHECKING

from compute_ops.core.rental_run import RentalRun
from compute_ops.core.state.attempts import Attempt
from compute_ops.core.state.creation_request import CreateRequest
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.operations import RentalStart, begin
from compute_ops.core.state.pin_slots import inspect_pins
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from compute_ops.core.state.exposure import ExposureReview
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.rental import Rental
    from compute_ops.core.state.terms import Quote
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.verified_account import VerifiedAccount


def _release(run: RentalRun) -> None:
    """Revoke any send grant; free the operation lock only if it is still held."""
    run.grant.revoke()
    if run.owner.activity.current == run.attempt.op_id:
        run.finish()


@contextmanager
def begin_locked_rental[T](  # noqa: PLR0913
    owner: WriterLock,
    access: StateAccess,
    proof: VerifiedAccount,
    policy: Rental,
    first: Quote,
    *,
    check: Callable[[], T],
    exposure: ExposureReview | None = None,
    expected: Stamp | None = None,
) -> Iterator[tuple[RentalRun, T]]:
    """Begin the rental under a writer the caller already holds, never nesting W.

    ``check`` runs before anything is recorded; a refusal from it records nothing.
    With ``expected`` the guarded begin refuses any other local state, so a change
    since the caller's plan is never re-baselined. The first dispatch is armed
    once recorded, and O is released however the block ends; W stays the caller's.
    """
    owner.require_root(access.root)
    checked = check()
    at = access.clock()
    stamp = local_evidence(owner.root).observed if expected is None else expected
    ask = CreateRequest(first, inspect_pins(owner.root / "active"), exposure)
    started = begin(owner, Decision(stamp, proof, at), RentalStart(policy, ask))
    if not isinstance(started, Attempt):
        message = "Expected a rental attempt"
        raise StateError(message)
    run = RentalRun(owner, proof, access.clock, started, access.tool)
    run.grant.arm(started.attempt_id)
    try:
        yield run, checked
    except BaseException as error:
        try:
            _release(run)
        except Exception as again:  # noqa: BLE001 - the first error stands
            error.add_note(f"Releasing the rental's lock failed too: {again}")
        raise
    _release(run)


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
    with (
        writer(access.root) as owner,
        begin_locked_rental(owner, access, proof, policy, first, check=check) as run,
    ):
        yield run
