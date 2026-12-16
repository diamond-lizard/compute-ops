"""Look up the recorded label and live machine for a volume deletion preview."""

from dataclasses import replace
from typing import TYPE_CHECKING

from vast_engine.destroy_preview import UNCLAIMED, DestructionPreview, volume_preview
from vast_engine.identity import ResourceKind
from vast_engine.preview_local import read_recorded, require_unchanged
from vast_engine.vast_volumes import find_volume
from vast_engine.volume_reuse import whole

if TYPE_CHECKING:
    from vast_engine.state_access import StateAccess
    from vast_engine.vast_client import VastClient


def volume_preview_for(
    client: VastClient,
    access: StateAccess,
    volume_vast_id: int,
) -> DestructionPreview:
    """Join the recorded label to the machine vast.ai says the volume sits on.

    Placement is a live fact, never a stored one: a volume the account does
    not list is shown without a machine. A volume with no record is reported
    as unclaimed.
    """
    seen = read_recorded(access, ResourceKind.VOLUME, volume_vast_id)
    listed = find_volume(client, volume_vast_id)
    machine = None if listed is None else whole(listed.get("machine_id"))
    require_unchanged(access, seen)
    label = UNCLAIMED if seen.label is None else seen.label
    shown = volume_preview(volume_vast_id, label, machine)
    return replace(shown, recovery=seen.recovery)
