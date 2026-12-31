#!/usr/bin/env python3
# Run a real rental operation holding the writer and execution locks in tests.
"""Every write is one stamped step of the operation; the locks stay held."""

from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from attempt_support import INSTANCE, POLICY, VOLUME
from name_support import checked
from state_fixtures import Bound, decided

from compute_ops.core.state.attempts import Attempt, mark_unclear
from compute_ops.core.state.confirmation import confirm
from compute_ops.core.state.creation_request import CreateRequest
from compute_ops.core.state.creation_result import CreationResult
from compute_ops.core.state.dispatch import record_dispatch
from compute_ops.core.state.locks import WriterLock, writer
from compute_ops.core.state.operation_ids import OperationIds
from compute_ops.core.state.operation_steps import finish, step
from compute_ops.core.state.operations import RentalStart, begin
from compute_ops.core.state.pin_slots import inspect_pins
from compute_ops.core.state.resources import Observation, Provenance, Resource, Target
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterator
    from pathlib import Path

    from compute_ops.core.state.rental import Rental
    from compute_ops.core.state.terms import Quote


def offer(root: Path, quote: Quote, prefix: str = POLICY.prefix) -> CreateRequest:
    """Pair a rechecked quote with the installation's real pin directory."""
    return CreateRequest(quote, inspect_pins(root / "active"), checked(prefix))


@dataclass(slots=True)
class Execution:
    """The running rental: its writer, latest dispatch and an advancing clock."""

    owner: WriterLock
    bound: Bound
    attempt: Attempt
    now: int

    @contextmanager
    def step(self) -> Iterator[sqlite3.Connection]:
        """Open one guarded transaction of the running operation at the clock."""
        choice = decided(self.owner, self.bound.account, self.now)
        with step(self.owner, choice, self.attempt.op_id) as db:
            yield db

    def confirm(self, native_id: str, how: Provenance = Provenance.RENTAL) -> Resource:
        """Record the resource created by the latest dispatch and confirm it."""
        self.now += 1
        sent = self.attempt
        target = Target(
            ResourceId(sent.provider, native_id), sent.quote.kind, sent.label
        )
        seen = Observation(target, self.now, inspect_pins(self.owner.root / "active"))
        result = CreationResult(sent.attempt_id, seen, how)
        with self.step() as db:
            return confirm(db, self.bound.account, result)

    def dispatch_instance(self) -> Attempt:
        """Begin the instance stage, after any fresh storage was confirmed."""
        self.now += 1
        prefix = self.attempt.label.rpartition("_")[0]
        ask = offer(self.owner.root, INSTANCE, prefix)
        with self.step() as db:
            slot = OperationIds(db, self.attempt.op_id)
            self.attempt = record_dispatch(slot, self.bound.account, ask, self.now)
        return self.attempt

    def unclear(self) -> None:
        """Retain the possible charge after an ambiguous reply."""
        self.now += 1
        with self.step() as db:
            mark_unclear(db, self.bound.account, self.attempt.attempt_id, self.now)

    def finish(self) -> None:
        """Release the execution lock; durable obligations remain."""
        finish(self.owner, self.attempt.op_id)


@contextmanager
def running(bound: Bound, policy: Rental = POLICY) -> Iterator[Execution]:
    """Begin a rental under a fresh writer and hold W and O until the block ends."""
    attached = policy.attachment
    fresh = attached is not None and attached.existing is None
    with writer(bound.root) as held:
        choice = decided(held, bound.account, 1)
        ask = offer(bound.root, VOLUME if fresh else INSTANCE, policy.prefix)
        started = begin(held, choice, RentalStart(policy, ask))
        assert isinstance(started, Attempt)
        yield Execution(held, bound, started, 1)
