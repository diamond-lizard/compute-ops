#!/usr/bin/env python3
# Imported by the cleanup target: record the instruction for its next delete.
"""A volume which must be kept gets no instruction, so none is left unsent."""

from typing import TYPE_CHECKING

from compute_ops.core import rental_cleanup_send as out
from compute_ops.core.deletion_port import Target
from compute_ops.core.state.cleanup_intent import authorize_cleanup
from compute_ops.core.state.operation_steps import step

if TYPE_CHECKING:
    from compute_ops.core import rental_cleanup_lookup as look
    from compute_ops.core.state.cleanup_state import Cleanup
    from compute_ops.core.state.deletion_types import TargetCheck
    from compute_ops.core.state.operation_write import Decision


def open_intent(
    c: look.Cleaner,
    work: Cleanup,
    bound: tuple[TargetCheck, Decision],
    found: look.Findings,
) -> out.Turn:
    """Record the delete at the bound stamp, after any survey it needs."""
    check, choice = bound
    target = Target(check.identity, check.kind)
    if (kept := out.held(c, target, found)) is not None:
        return kept
    with step(c.run.owner, choice, work.op_id) as db:
        authorize_cleanup(db, c.run.proof, work.op_id, check, choice.at)
    return out.Turn.AGAIN
