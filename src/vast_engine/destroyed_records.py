"""Forgetting the record of something that has just been deliberately destroyed.

A record describes what this project has created. Once the operator has
destroyed one of those things on purpose, keeping its record would mean the
reconciliation check reporting it as missing for ever after --- which would bury
the case that check exists for: something that disappeared without anyone here
asking, through vast.ai's own console or by a host going away.

Records are kept against the attempt that created a resource rather than against
the identifier vast.ai later gave it, so the record to forget is the one whose
identifier matches what was destroyed.
"""

from pathlib import Path

from vast_engine.record_store import delete_record, list_records
from vast_engine.state_records import InstanceRecord, VolumeRecord


def forget_instance(state_dir: Path, instance_vast_id: int) -> bool:
    """Forget the record of one destroyed instance, if there was one."""
    return forget_by_vast_id(state_dir, InstanceRecord, instance_vast_id)


def forget_volume(state_dir: Path, volume_vast_id: int) -> bool:
    """Forget the record of one deleted volume, if there was one."""
    return forget_by_vast_id(state_dir, VolumeRecord, volume_vast_id)


def forget_by_vast_id[CreatedRecord: (InstanceRecord, VolumeRecord)](
    state_dir: Path,
    record_type: type[CreatedRecord],
    vast_id: int,
) -> bool:
    """Forget whichever record carries one vast.ai identifier.

    Only the two kinds of record describing something created on vast.ai can be
    forgotten this way; they are the only ones carrying an identifier it issued.
    """
    for record in list_records(state_dir, record_type):
        if record.vast_id == vast_id:
            return delete_record(state_dir, record_type, record.attempt_id)
    return False
