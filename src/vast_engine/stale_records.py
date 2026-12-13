"""What both workflows' records say about one vanished identifier."""

from collections.abc import Sequence
from pathlib import Path

from vast_engine.destroyed_records import forget_instance, forget_volume
from vast_engine.host_keys import forget as forget_host_key
from vast_engine.record_store import list_records
from vast_engine.state_records import HostKeyRecord, InstanceRecord, VolumeRecord


def find_stale(state_dirs: Sequence[Path], vast_id: int) -> list[str]:
    """Return one line per record the identifier leaves behind."""
    recorded: list[str] = []
    for state_dir in state_dirs:
        recorded.extend(
            f"instance record '{record.label}'"
            for record in list_records(state_dir, InstanceRecord)
            if record.vast_id == vast_id
        )
        recorded.extend(
            f"volume record '{record.label}'"
            for record in list_records(state_dir, VolumeRecord)
            if record.vast_id == vast_id
        )
        keys = list_records(state_dir, HostKeyRecord)
        if any(key.instance_vast_id == vast_id for key in keys):
            recorded.append("host-key record")
    return recorded


def discard_all(state_dirs: Sequence[Path], vast_id: int) -> None:
    """Remove every trace of the identifier from every workflow's area."""
    for state_dir in state_dirs:
        forget_host_key(state_dir, vast_id)
        forget_instance(state_dir, vast_id)
        forget_volume(state_dir, vast_id)


def describe(vast_id: int, recorded: Sequence[str]) -> str:
    """Return what will be forgotten, and what forgetting means."""
    listing = "\n".join(f"  - {item}" for item in recorded)
    return (
        f"Forgetting {vast_id} removes:\n{listing}\n"
        "reconcile stops reporting them; if a cache lived on such a volume, "
        "the next rental on that machine starts cold."
    )
