"""Reading and writing the local record of what speakjump-ops has created.

Records of one kind live together in one JSON file per workflow, written whole
and atomically on every change. The data is small enough that this is simpler
and easier to reason about than a file per record, and it keeps a workflow's
whole record of one kind consistent at every moment.

The functions here are deliberately plain and separate, each doing one thing to
one kind of record, so that each can be exercised directly in a test rather than
through some larger object that owns them.
"""

import json
from collections.abc import Mapping
from dataclasses import asdict
from pathlib import Path
from typing import Any

from vast_engine.atomic_write import write_json_atomically
from vast_engine.record_kinds import Record, RecordT, record_key, store_path


def read_record(
    state_dir: Path,
    record_type: type[RecordT],
    key: str,
) -> RecordT | None:
    """Return one record by identifier, or None when there is no such record."""
    return load_all(state_dir, record_type).get(key)


def list_records(state_dir: Path, record_type: type[RecordT]) -> list[RecordT]:
    """Return every record of one kind, in no particular order."""
    return list(load_all(state_dir, record_type).values())


def save_record(state_dir: Path, record: RecordT) -> None:
    """Write one record, replacing any earlier record with the same identifier."""
    record_type = type(record)
    records = load_all(state_dir, record_type)
    records[record_key(record)] = record
    write_all(state_dir, record_type, records)


def delete_record(state_dir: Path, record_type: type[RecordT], key: str) -> bool:
    """Delete one record, returning whether there had been one to delete."""
    records = load_all(state_dir, record_type)
    if records.pop(key, None) is None:
        return False
    write_all(state_dir, record_type, records)
    return True


def load_all(state_dir: Path, record_type: type[RecordT]) -> dict[str, RecordT]:
    """Return every record of one kind, keyed by identifier.

    A file that has never been written is not an error: it simply means nothing
    of that kind has been created yet.
    """
    path = store_path(state_dir, record_type)
    if not path.exists():
        return {}
    payloads: Any = json.loads(path.read_text(encoding="utf-8"))
    return {key: record_type(**value) for key, value in payloads.items()}


def write_all(
    state_dir: Path,
    record_type: type[RecordT],
    records: Mapping[str, RecordT],
) -> None:
    """Write every record of one kind at once, atomically."""
    payloads = {key: as_payload(record) for key, record in records.items()}
    write_json_atomically(store_path(state_dir, record_type), payloads)


def as_payload(record: Record) -> dict[str, Any]:
    """Return a record as the plain data that is written to disk."""
    return asdict(record)
