#!/usr/bin/env python3
# Run the short guarded steps of one rental held under its writer and operation.
"""Never keep a guard or a transaction across provider calls."""

from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.core.create_attempt_types import DispatchGrant
from compute_ops.core.state import operation_steps
from compute_ops.core.state.attempts import mark_unclear
from compute_ops.core.state.confirmation import record_result
from compute_ops.core.state.creation_request import CreateRequest
from compute_ops.core.state.creation_result import CreationResult
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.dispatch import record_dispatch
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_ids import OperationIds
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.pin_slots import inspect_pins
from compute_ops.core.state.resources import Observation, Provenance, Target
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.state.term_reads import attached_volume
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterator

    from compute_ops.core.progress_preference import ProgressPreference
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.names import CheckedName
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.state.terms import Quote
    from compute_ops.core.state_access import Clock
    from compute_ops.core.tool_identity import ToolIdentity
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(slots=True)
class RentalRun:
    """The running rental; only its own commit of a new dispatch may arm ``grant``."""

    owner: WriterLock
    proof: VerifiedAccount
    clock: Clock
    attempt: Attempt
    tool: ToolIdentity = DEFAULT_TOOL_IDENTITY
    progress: ProgressPreference | None = None
    unsaved: tuple[ResourceKind, ResourceId] | None = None  # a create not saved
    grant: DispatchGrant = field(default_factory=DispatchGrant, init=False)

    @contextmanager
    def step(self, at: int) -> Iterator[sqlite3.Connection]:
        """Open one guarded transaction of this operation at a clock reading."""
        stamp = local_evidence(self.owner.root).observed
        choice = Decision(stamp, self.proof, at)
        with operation_steps.step(self.owner, choice, self.attempt.op_id) as db:
            yield db

    def dispatch(self, quote: Quote, name: CheckedName) -> Attempt:
        """Record the next creation stage's exact terms before anything is sent."""
        at = self.clock()
        ask = CreateRequest(quote, inspect_pins(self.owner.root / "active"), name)
        with self.step(at) as db:
            slot = OperationIds(db, self.attempt.op_id)
            self.attempt = record_dispatch(slot, self.proof, ask, at)
        self.grant.arm(self.attempt.attempt_id)
        return self.attempt

    def attached(self) -> ResourceId | None:
        """Read the volume the current instance dispatch durably links."""
        with installation(self.owner.root) as tree, snapshot(tree) as db:
            return attached_volume(db, self.attempt.attempt_id)

    def confirm(self, native_id: str, *, looked_up: bool = False) -> Resource:
        """Record the current dispatch's resource; ``looked_up``: read, not replied."""
        self.owner.activity.require_current(self.attempt.op_id)
        at, sent = self.clock(), self.attempt
        identity = ResourceId(sent.provider, native_id)
        target = Target(identity, sent.quote.kind, sent.label)
        seen = Observation(target, at, inspect_pins(self.owner.root / "active"))
        result = CreationResult(sent.attempt_id, seen, Provenance.RENTAL, looked_up)
        stamp = local_evidence(self.owner.root).observed
        with installation(self.owner.root, self.owner) as tree:
            return record_result(tree.path, tree, stamp, self.proof, result)

    def unclear(self, candidate_id: str | None = None) -> None:
        """Retain the possible charge, and any candidate, after an unknown outcome."""
        at = self.clock()
        with self.step(at) as db:
            mark_unclear(db, self.proof, self.attempt.attempt_id, at, candidate_id)

    def finish(self) -> None:
        """Release the execution lock; durable obligations remain."""
        self.grant.revoke()
        operation_steps.finish(self.owner, self.attempt.op_id)
