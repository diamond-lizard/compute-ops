"""Assemble the destruction warning from local and provider evidence.

The recorded accepted price and label come from one guarded read of the state,
which is checked again after the provider has answered. Callers can identify
work on any live instance, independently of those records.
"""

from typing import TYPE_CHECKING

from compute_ops.core.destroy_preview import (
    CLOSES_PENDING,
    UNCLAIMED,
    DestructionPreview,
    RunningWork,
)
from compute_ops.core.native_ids import native_text
from compute_ops.core.preview_local import read_recorded, require_unchanged
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.instance_preview_costs import detail
from compute_ops.providers.vast.instance_start import started_at
from compute_ops.providers.vast.instance_states import absent_for_destroy
from compute_ops.providers.vast.vast_charges import bandwidth_charges
from compute_ops.providers.vast.vast_instances import get_instance

if TYPE_CHECKING:
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.vast.vast_client import VastClient


def instance_preview_for(
    client: VastClient,
    access: StateAccess,
    instance_vast_id: int,
    now: float,
    *,
    running_work: RunningWork | None = None,
) -> DestructionPreview:
    """Return what destroying one instance means, priced where possible.

    An identifier the account does not list is refused here outright, before
    anything is shown or asked, unless a deletion is still pending for it: the
    preview then offers to close that deletion, which sends nothing.
    """
    seen = read_recorded(access, ResourceKind.INSTANCE, native_text(instance_vast_id))
    record = get_instance(client, instance_vast_id)
    if record is None:
        if not seen.pending_deletion:
            raise absent_for_destroy(instance_vast_id, access.tool.command_name)
        require_unchanged(access, seen)
        return DestructionPreview(
            what=f"instance {instance_vast_id}",
            label=UNCLAIMED if seen.label is None else seen.label,
            detail=CLOSES_PENDING,
            read=seen,
            absent=True,
        )
    work = () if running_work is None else running_work(instance_vast_id)
    started = started_at(record)
    bandwidth = (
        None
        if started is None
        else bandwidth_charges(client, instance_vast_id, int(started), int(now))
    )
    require_unchanged(access, seen)
    return DestructionPreview(
        what=f"instance {instance_vast_id}",
        label=UNCLAIMED if seen.label is None else seen.label,
        detail=detail(record, seen.hourly_rate, now, bandwidth),
        work_in_progress=work,
        read=seen,
    )
