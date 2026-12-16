#!/usr/bin/env python3
# Run the short guarded steps of one rental held under its writer and operation.
"""Never keep a guard or a transaction across provider calls."""

from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from vast_engine.identity import ResourceId
from vast_engine.state import operation_steps
from vast_engine.state.attempts import mark_unclear
from vast_engine.state.confirmation import record_result
from vast_engine.state.creation_request import CreateRequest
from vast_engine.state.creation_result import CreationResult
from vast_engine.state.database import snapshot
from vast_engine.state.dispatch import record_dispatch
from vast_engine.state.installation import installation
from vast_engine.state.operation_ids import OperationIds
from vast_engine.state.operation_write import Decision
from vast_engine.state.pin_slots import inspect_pins
from vast_engine.state.resources import Observation, Provenance, Target
from vast_engine.state.snapshots import local_evidence
from vast_engine.state.term_reads import attached_volume

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterator

    from vast_engine.state.attempts import Attempt
    from vast_engine.state.bindings import VerifiedAccount
    from vast_engine.state.locks import WriterLock
    from vast_engine.state.resources import Resource
    from vast_engine.state.terms import Quote
    from vast_engine.state_access import Clock


@dataclass(slots=True)
class RentalRun:
    """The running rental: its writer, verified owner and latest dispatch."""

    owner: WriterLock
    proof: VerifiedAccount
    clock: Clock
    attempt: Attempt

    @contextmanager
    def step(self, at: int) -> Iterator[sqlite3.Connection]:
        """Open one guarded transaction of this operation at a clock reading."""
        stamp = local_evidence(self.owner.root).observed
        choice = Decision(stamp, self.proof, at)
        with operation_steps.step(self.owner, choice, self.attempt.op_id) as db:
            yield db

    def dispatch(self, quote: Quote) -> Attempt:
        """Record the next creation stage's exact terms before anything is sent."""
        at = self.clock()
        ask = CreateRequest(quote, inspect_pins(self.owner.root / "active"))
        with self.step(at) as db:
            slot = OperationIds(db, self.attempt.op_id)
            self.attempt = record_dispatch(slot, self.proof, ask, at)
        return self.attempt

    def attached(self) -> ResourceId | None:
        """Read the volume the current instance dispatch durably links."""
        with installation(self.owner.root) as tree, snapshot(tree) as db:
            return attached_volume(db, self.attempt.attempt_id)

    def confirm(self, native_id: str) -> Resource:
        """Record and confirm the resource the current dispatch created."""
        self.owner.activity.require_current(self.attempt.op_id)
        at, sent = self.clock(), self.attempt
        identity = ResourceId(sent.provider, native_id)
        target = Target(identity, sent.quote.kind, sent.label)
        pins = inspect_pins(self.owner.root / "active")
        seen = Observation(target, at, pins)
        result = CreationResult(sent.attempt_id, seen, Provenance.RENTAL)
        stamp = local_evidence(self.owner.root).observed
        with installation(self.owner.root, self.owner) as tree:
            return record_result(tree.path, tree, stamp, self.proof, result)

    def unclear(self) -> None:
        """Retain the possible charge after an outcome nobody could establish."""
        at = self.clock()
        with self.step(at) as db:
            mark_unclear(db, self.proof, self.attempt.attempt_id, at)

    def finish(self) -> None:
        """Release the execution lock; durable obligations remain."""
        operation_steps.finish(self.owner, self.attempt.op_id)
