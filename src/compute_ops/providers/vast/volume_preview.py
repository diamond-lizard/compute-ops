"""Look up the recorded label and live machine for a volume deletion preview."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.destroy_preview import (
    CLOSES_PENDING,
    UNCLAIMED,
    DestructionPreview,
)
from compute_ops.core.native_ids import native_text
from compute_ops.core.preview_local import read_recorded, require_unchanged
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.verified_account import key_warning
from compute_ops.providers.vast.vast_volumes import find_volume
from compute_ops.providers.vast.volume_reuse import whole

if TYPE_CHECKING:
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.vast.vast_client import VastClient


_OWED: Final = (
    "vast.ai does not currently list this volume, and the delete its failed rental "
    "owes has had no answer, so it may exist and be billing. Agreeing sends its "
    "delete before its absence is accepted; deleting permanently erases all its data"
)


def volume_preview_for(
    client: VastClient,
    access: StateAccess,
    volume_vast_id: int,
) -> DestructionPreview:
    """Join the recorded label to the machine vast.ai says the volume sits on.

    Placement is a live fact, never a stored one: a volume the account does
    not list is shown without a machine, or, when a deletion is still pending
    for it, as one whose agreement only closes that deletion. One whose failed
    rental still owes a delete is sent to although unlisted. A volume with no
    record is reported as unclaimed.
    """
    seen = read_recorded(access, ResourceKind.VOLUME, native_text(volume_vast_id))
    listed = find_volume(client, volume_vast_id)
    machine = None if listed is None else whole(listed.get("machine_id"))
    require_unchanged(access, seen)
    unlisted = listed is None and seen.sends_first
    absent = listed is None and seen.pending_deletion and not unlisted
    if unlisted:
        detail = _OWED
    elif absent:
        sighted = seen.sees_every_instance
        warning = key_warning(seen.kind, sees_every_instance=sighted)
        detail = f"{CLOSES_PENDING} {warning}"
    else:
        where = "vast.ai does not list it, so its machine is unknown"
        if machine is not None:
            where = f"on machine {machine}"
        detail = f"{where}; deleting this volume permanently erases all its data"
    for item in seen.unseen:
        detail += (
            f"\n  Warning: it was attached to {item}, which the provider has never "
            "shown. That instance may still exist and be using it"
        )
    unshown = {item.instance.native_id for item in seen.unseen}
    for native in (n for n in seen.attached if n not in unshown):
        detail += (
            f"\n  Warning: a rental attached it to instance {seen.identity.provider}:"
            f"{native}, which has a record here. That instance may be using it"
        )
    return DestructionPreview(
        what=f"volume {volume_vast_id}",
        label=UNCLAIMED if seen.label is None else seen.label,
        detail=detail,
        read=seen,
        absent=absent,
        unlisted=unlisted,
    )
