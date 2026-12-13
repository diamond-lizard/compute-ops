"""Trusting a rented instance's host key the first time, and only the first.

Every rented instance is a brand-new machine whose key nobody could have
verified in advance, so the first key it presents is recorded and trusted. What
that buys is the check afterwards: a key that changes during that same
instance's life is something genuinely wrong, and is reported rather than
quietly accepted.

The record belongs to the instance's own identifier, never to the address it
answered on. vast.ai recycles proxy hosts and ports between instances, so an
address-keyed record would eventually accuse an unrelated instance of having
been tampered with.
"""

from datetime import UTC, datetime
from pathlib import Path

from vast_engine.record_store import delete_record, read_record, save_record
from vast_engine.ssh_errors import HostKeyChangedError
from vast_engine.state_records import HostKeyRecord

KNOWN_HOSTS_DIR_NAME = "known-hosts"


def known_hosts_dir(state_dir: Path) -> Path:
    """Return where per-instance known-hosts files are kept for a workflow."""
    return state_dir / KNOWN_HOSTS_DIR_NAME


def trust_or_verify(
    state_dir: Path,
    instance_vast_id: int,
    fingerprint: str,
) -> HostKeyRecord:
    """Record an instance's key the first time, and check it every time after.

    A fingerprint that could not be read at all is not treated as a mismatch:
    not knowing which key was presented and knowing it is a different one are
    very different things, and only the second is a reason to stop.
    """
    known = read_record(state_dir, HostKeyRecord, str(instance_vast_id))
    if known is None:
        return remember(state_dir, instance_vast_id, fingerprint)
    if fingerprint and fingerprint != known.fingerprint:
        raise HostKeyChangedError(instance_vast_id, known.fingerprint, fingerprint)
    return known


def remember(state_dir: Path, instance_vast_id: int, fingerprint: str) -> HostKeyRecord:
    """Record the key an instance presented on the first connection to it."""
    record = HostKeyRecord(
        instance_vast_id=instance_vast_id,
        fingerprint=fingerprint,
        recorded_at=datetime.now(UTC).isoformat(),
    )
    save_record(state_dir, record)
    return record


def forget(state_dir: Path, instance_vast_id: int) -> None:
    """Discard what was recorded for an instance that no longer exists.

    Done when an instance is destroyed, so that the address and port it used,
    handed out again to somebody else's instance, cannot be mistaken for it.
    """
    delete_record(state_dir, HostKeyRecord, str(instance_vast_id))
    known_hosts_dir(state_dir).joinpath(str(instance_vast_id)).unlink(missing_ok=True)
