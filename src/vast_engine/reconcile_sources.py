"""Reading both sides of the comparison: the account, and the local records.

Only resources carrying speakjump-ops's own label are read from the account, so
nothing else the operator runs there is ever reported on, let alone acted upon.

Both workflows' records are read, because the label says which tool created a
resource but not which workflow did. Reading only one workflow's records would
report the other's perfectly well-tracked instance as unaccounted for.
"""

from collections.abc import Sequence
from pathlib import Path

from vast_engine.adoption import volume_name
from vast_engine.labels import is_ours
from vast_engine.reconcile_types import ResourceView
from vast_engine.record_store import list_records
from vast_engine.state_records import InstanceRecord, VolumeRecord
from vast_engine.vast_client import VastClient
from vast_engine.vast_instance_listing import list_instances
from vast_engine.vast_payloads import Record
from vast_engine.vast_volumes import list_volumes

INSTANCE = "instance"
VOLUME = "volume"


def live_resources(client: VastClient) -> list[ResourceView]:
    """Return everything on the account that carries this tool's own label."""
    instances = [
        as_view(INSTANCE, str(record.get("label", "")), record)
        for record in list_instances(client)
        if is_ours(str(record.get("label", "")))
    ]
    volumes = [
        as_view(VOLUME, volume_name(record) or "", record)
        for record in list_volumes(client)
        if is_ours(volume_name(record) or "")
    ]
    return instances + volumes


def recorded_resources(state_dirs: Sequence[Path]) -> list[ResourceView]:
    """Return everything both workflows' records claim to have created."""
    found: list[ResourceView] = []
    for state_dir in state_dirs:
        found.extend(recorded_in(state_dir))
    return found


def claiming(
    state_dirs: Sequence[Path],
    instance_vast_id: int,
) -> tuple[Path, InstanceRecord] | None:
    """Return the first workflow whose records claim an instance, with its record.

    The claimant decides where the instance's host key was recorded and which
    runs are its; an instance nobody claims has neither answer to give.
    """
    for state_dir in state_dirs:
        claimed = [
            record
            for record in list_records(state_dir, InstanceRecord)
            if record.vast_id == instance_vast_id
        ]
        if claimed:
            return state_dir, claimed[0]
    return None


def recorded_in(state_dir: Path) -> list[ResourceView]:
    """Return what one workflow's own records claim."""
    instances = [
        ResourceView(INSTANCE, record.label, record.vast_id)
        for record in list_records(state_dir, InstanceRecord)
    ]
    volumes = [
        ResourceView(VOLUME, record.label, record.vast_id, record.machine_id)
        for record in list_records(state_dir, VolumeRecord)
    ]
    return instances + volumes


def as_view(kind: str, label: str, record: Record) -> ResourceView:
    """Return one of vast.ai's records as the small view compared against."""
    return ResourceView(
        kind=kind,
        label=label,
        vast_id=whole(record, "id"),
        machine_id=whole(record, "machine_id"),
    )


def whole(record: Record, key: str) -> int | None:
    """Return a whole-number field, or None where vast.ai reported none."""
    value = record.get(key)
    return value if isinstance(value, int) and not isinstance(value, bool) else None
