"""Word the report of earlier work from plain recorded facts; nothing is opened."""

from typing import TYPE_CHECKING

from compute_ops.core.rent_prior_report import prior_lines
from compute_ops.core.rent_report import Prior
from compute_ops.core.state.cleanup_origins import Origin
from compute_ops.core.state.cleanup_state import Cleanup
from compute_ops.core.state.deletion_types import DeleteBudget
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from compute_ops.core.rental_recovery_report import Recovery

MACHINE = ResourceId("vast", "7421")
DISK = ResourceId("vast", "55")
BILLING = "it may still exist and be billing"
DROP_MACHINE = "; to delete: compute-ops destroy-instance vast:7421"
DROP_DISK = "; to delete: compute-ops destroy-volume vast:55"
AFTER = ", only after instance vast:7421 is gone"
LEFT = f"instance vast:7421 is not confirmed gone; {BILLING}"
LEFT_DISK = f"volume vast:55 is not confirmed gone; {BILLING}"


def origin(
    identity: ResourceId | None, *, gone: bool = False, acked: bool = False
) -> Origin:
    """Record one original creation with the label ``lbl``."""
    return Origin("attempt", "lbl", identity, gone, acked, acknowledged=acked)


def work(
    machine: Origin,
    disk: Origin | None,
    policy: str = "required",
    existing: ResourceId | None = None,
) -> Cleanup:
    """Record a failed rental with its volume cleanup ``policy``."""
    budget = DeleteBudget(3, 7)
    rental = "required"
    return Cleanup("op-1", "vast", budget, machine, disk, rental, policy, existing)


def said(recovery: Recovery) -> list[str]:
    """Word what a recovery pass left, with no earlier deletion."""
    return prior_lines(Prior((), recovery, DEFAULT_TOOL_IDENTITY))
