"""Creating a persistent volume with an attempt written down before the call.

A volume costs storage from the moment it exists, and is tied for good to the
machine it was created on, so it is created as carefully as an instance: the
attempt first, then the call, then the account itself asked what came of it.

vast.ai answers a creation with a name and no identifier, so the identifier is
looked up afterwards by that name. Where it cannot be established, the record
keeps the label and says the identifier is not known yet, rather than inventing
one, and the attempt is left plainly unclear for reconciliation to surface.
"""

from pathlib import Path

from vast_engine.adoption import settled_identifier
from vast_engine.attempts import begin_attempt, set_attempt_status
from vast_engine.record_store import save_record
from vast_engine.retry_errors import AmbiguousOutcomeError
from vast_engine.state_records import AttemptRecord, AttemptStatus, VolumeRecord
from vast_engine.vast_client import VastClient
from vast_engine.vast_volumes import create_volume

VOLUME_KIND = "volume"


def create_labelled_volume(
    client: VastClient,
    state_dir: Path,
    offer_id: int,
    size_gb: int,
    machine_id: int,
) -> VolumeRecord:
    """Create one volume on one machine, carefully and once only.

    The machine is recorded because a volume cannot move to another one: it is
    what decides where this cache can be used again.
    """
    attempt = begin_attempt(state_dir, VOLUME_KIND)
    vast_id = attempt_creation(client, state_dir, attempt, offer_id, size_gb)
    record = VolumeRecord(
        attempt_id=attempt.attempt_id,
        label=attempt.label,
        offer_id=offer_id,
        price_per_hour=0.0,
        machine_id=machine_id,
        vast_id=vast_id,
    )
    save_record(state_dir, record)
    settle(state_dir, attempt.attempt_id, vast_id)
    return record


def attempt_creation(
    client: VastClient,
    state_dir: Path,
    attempt: AttemptRecord,
    offer_id: int,
    size_gb: int,
) -> int | None:
    """Create the volume, resolving an unclear outcome by asking vast.ai."""
    try:
        create_volume(client, offer_id, size_gb, attempt.label)
    except AmbiguousOutcomeError:
        adopted = settled_identifier(client, attempt.label)
        if adopted is None:
            set_attempt_status(state_dir, attempt.attempt_id, AttemptStatus.UNCLEAR)
            raise
        return adopted
    return settled_identifier(client, attempt.label)


def settle(state_dir: Path, attempt_id: str, vast_id: int | None) -> None:
    """Confirm the attempt, or leave it unclear when nothing was found.

    A volume whose identifier could not be established is left unclear on
    purpose: reconciliation is then what surfaces it, rather than a record that
    quietly claims more than is actually known.
    """
    status = AttemptStatus.CONFIRMED if vast_id is not None else AttemptStatus.UNCLEAR
    set_attempt_status(state_dir, attempt_id, status)
