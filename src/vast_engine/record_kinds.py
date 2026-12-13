"""Which file each kind of record lives in, and what identifies one.

Kept apart from the operations that read and write records, so that adding a
new kind of record is a change in one small place rather than throughout the
store. Nothing here touches the filesystem.
"""

from collections.abc import Mapping
from pathlib import Path
from typing import Final, TypeVar

from vast_engine.state_records import (
    AttemptRecord,
    HostKeyRecord,
    InstanceRecord,
    RunRecord,
    VolumeRecord,
)

Record = AttemptRecord | HostKeyRecord | InstanceRecord | RunRecord | VolumeRecord
RecordT = TypeVar(
    "RecordT",
    AttemptRecord,
    HostKeyRecord,
    InstanceRecord,
    RunRecord,
    VolumeRecord,
)

FILE_NAMES: Final[Mapping[type[Record], str]] = {
    AttemptRecord: "attempts.json",
    HostKeyRecord: "host-keys.json",
    InstanceRecord: "instances.json",
    RunRecord: "runs.json",
    VolumeRecord: "volumes.json",
}

KEY_FIELDS: Final[Mapping[type[Record], str]] = {
    AttemptRecord: "attempt_id",
    HostKeyRecord: "instance_vast_id",
    InstanceRecord: "attempt_id",
    RunRecord: "run_id",
    VolumeRecord: "attempt_id",
}


def store_path(state_dir: Path, record_type: type[Record]) -> Path:
    """Return the file holding every record of one kind, for one workflow."""
    return state_dir / FILE_NAMES[record_type]


def record_key(record: Record) -> str:
    """Return the identifier a record is stored under."""
    return str(getattr(record, KEY_FIELDS[type(record)]))
