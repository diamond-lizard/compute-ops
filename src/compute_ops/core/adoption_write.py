#!/usr/bin/env python3
# Record one agreed target in a single guarded transaction, under the writer.
"""Gone records and pin slots end first; the agreed path then records the target."""

from typing import TYPE_CHECKING

from compute_ops.core.adoption_clear import (
    affected,
    dispose_replaced,
    end_earlier,
    finish_disposals,
)
from compute_ops.core.adoption_persist import is_new_record, persist
from compute_ops.core.adoption_stopped import stopped
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.pin_disposable import require_disposable
from compute_ops.core.state.pin_slots import inspect_pins
from compute_ops.core.state.resources import Observation
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.adoption_state import Local
    from compute_ops.core.adoption_types import Evidence
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.resources import Resource
    from compute_ops.providers.base.verified_account import VerifiedAccount


def record(
    owner: WriterLock,
    proof: VerifiedAccount,
    agreed: tuple[Evidence, Local],
    prefix: str,
    at: int,
) -> Resource:
    """Persist the path the operator agreed to, from freshly inspected pins.

    A new record of an instance is refused with nothing changed if a pin file
    cannot be disposed of. Otherwise gone records and automatic cleanup end
    first; a later failure says so, and adopting again finishes.
    """
    evidence, local = agreed
    target = evidence.target
    instance = target.kind is ResourceKind.INSTANCE
    decision = Decision(local.stamp, proof, at)
    new = is_new_record(local)
    committed = False
    if instance and new:
        require_disposable(owner, affected(target, local))
        committed = end_earlier(owner, decision, target, local)
    try:
        if instance and new:
            decision = finish_disposals(owner, decision, target)
        pins = inspect_pins(owner.root / "active") if instance else None
        live = Observation(target, at, pins)
        saved = persist(owner, decision, live, local, prefix)
    except (StateError, OSError) as error:
        if not committed:
            raise
        raise StateError(stopped(owner.root, target, local, error)) from error
    if instance and new:
        dispose_replaced(owner, decision, target, local)
    return saved
