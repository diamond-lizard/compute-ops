"""Assemble the destruction warning from local and provider evidence.

The recorded accepted price and label come from one guarded read of the state,
which is checked again after the provider has answered. Callers can identify
work on any live instance, independently of those records. Billed bandwidth is
information only: failing to read it is said in the warning and stops nothing.
"""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import PresenceUnknownError, Target
from compute_ops.core.destroy_preview import (
    UNCLAIMED,
    DestructionPreview,
    RunningWork,
)
from compute_ops.core.native_ids import native_text
from compute_ops.core.preview_local import read_recorded, require_unchanged
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.instance_preview_costs import detail
from compute_ops.providers.vast.instance_start import started_at
from compute_ops.providers.vast.instance_states import absent_for_destroy
from compute_ops.providers.vast.unlisted_preview import closing, listed, unlisted
from compute_ops.providers.vast.vast_charges import bandwidth_charges
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.vast_instances import get_instance

if TYPE_CHECKING:
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.provider_failures import FailureCause
    from compute_ops.providers.vast.vast_charges import BandwidthCharges
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record


def _require_requested(record: Record, instance_vast_id: int) -> None:
    """Refuse a record that does not carry exactly the requested integer ID."""
    seen = record.get("id")
    exact = isinstance(seen, int) and not isinstance(seen, bool)
    if not exact or seen != instance_vast_id:
        identity = ResourceId("vast", native_text(instance_vast_id))
        raise PresenceUnknownError(Target(identity, ResourceKind.INSTANCE))


def instance_preview_for(
    client: VastClient,
    access: StateAccess,
    instance_vast_id: int,
    now: float,
    *,
    running_work: RunningWork | None = None,
) -> DestructionPreview:
    """Return what destroying one instance means, priced where possible.

    An unlisted instance which was never shown, or whose failed rental still
    owes a delete, is previewed from its record, and agreeing sends the delete,
    unless its delete was acknowledged and the key sees every instance.
    Any other identifier the account does not list is refused here outright,
    before anything is shown or asked, unless a deletion is pending or
    acknowledged for it: the preview then offers to close that, which sends
    nothing. After an acknowledgement only a complete listing says it is gone; a
    listed row is previewed as live. A record for any other identifier is
    refused.
    """
    seen = read_recorded(access, ResourceKind.INSTANCE, native_text(instance_vast_id))
    record = get_instance(client, instance_vast_id)
    if record is None and seen.absence_closes:
        record = listed(client, instance_vast_id)
    if record is None:
        if seen.sends_first and not seen.absence_closes:
            require_unchanged(access, seen)
            return unlisted(seen, instance_vast_id)
        if not (seen.pending_deletion or seen.acknowledged):
            raise absent_for_destroy(
                instance_vast_id,
                access.tool.command_name,
                sees_every_instance=seen.sees_every_instance,
            )
        require_unchanged(access, seen)
        return closing(seen, instance_vast_id)
    _require_requested(record, instance_vast_id)
    work = () if running_work is None else running_work(instance_vast_id)
    started = started_at(record)
    bandwidth: BandwidthCharges | FailureCause | None = None
    if started is not None:
        try:
            bandwidth = bandwidth_charges(
                client, instance_vast_id, int(started), int(now)
            )
        except VastApiError as error:
            bandwidth = error.provider_failure.cause
    require_unchanged(access, seen)
    return DestructionPreview(
        what=f"instance {instance_vast_id}",
        label=UNCLAIMED if seen.label is None else seen.label,
        detail=detail(record, seen.hourly_rate, now, bandwidth),
        work_in_progress=work,
        read=seen,
    )
