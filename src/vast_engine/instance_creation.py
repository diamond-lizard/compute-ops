"""Creating an instance with an attempt written down before the call is made.

Creating one costs money the moment it succeeds, so the attempt is recorded
first, under an identifier that also goes into the instance's label. If contact
is then lost, the account itself can be asked what exists under that label.

What is never done here is create a second instance because the first outcome
was unclear. An attempt whose result cannot be established is left recorded as
unclear and reported, for the operator to resolve, rather than guessed at in
either direction.
"""

from collections.abc import Mapping
from pathlib import Path

from vast_engine.adoption import find_instance_by_label
from vast_engine.attempts import begin_attempt, set_attempt_status
from vast_engine.offer_validation import OfferGoneError, is_offer_gone
from vast_engine.record_store import save_record
from vast_engine.retry_errors import AmbiguousOutcomeError
from vast_engine.state_records import AttemptRecord, AttemptStatus, InstanceRecord
from vast_engine.vast_client import VastClient
from vast_engine.vast_errors import ApiStatusError
from vast_engine.vast_instances import create_instance

INSTANCE_KIND = "instance"


def create_labelled_instance(  # noqa: PLR0913
    client: VastClient,
    state_dir: Path,
    offer_id: int,
    price_per_hour: float,
    shape: Mapping[str, object],
    *,
    mount_path: str | None,
) -> InstanceRecord:
    """Create one instance from a named offer, carefully and once only.

    The label is this attempt's own, so whatever is created can be found again
    on vast.ai even if nothing about the outcome ever reached this machine.
    """
    attempt = begin_attempt(state_dir, INSTANCE_KIND)
    labelled = {**dict(shape), "label": attempt.label}
    vast_id = attempt_creation(client, state_dir, attempt, offer_id, labelled)
    record = InstanceRecord(
        attempt_id=attempt.attempt_id,
        label=attempt.label,
        offer_id=offer_id,
        price_per_hour=price_per_hour,
        vast_id=vast_id,
        mount_path=mount_path,
    )
    save_record(state_dir, record)
    set_attempt_status(state_dir, attempt.attempt_id, AttemptStatus.CONFIRMED)
    return record


def attempt_creation(
    client: VastClient,
    state_dir: Path,
    attempt: AttemptRecord,
    offer_id: int,
    shape: Mapping[str, object],
) -> int:
    """Make the creation call, resolving an unclear outcome by asking vast.ai."""
    try:
        return create_instance(client, offer_id, shape)
    except AmbiguousOutcomeError:
        adopted = adopted_instance_id(client, attempt.label)
        if adopted is None:
            set_attempt_status(state_dir, attempt.attempt_id, AttemptStatus.UNCLEAR)
            raise
        return adopted
    except ApiStatusError as error:
        set_attempt_status(state_dir, attempt.attempt_id, AttemptStatus.ABANDONED)
        if is_offer_gone(error):
            raise OfferGoneError(offer_id) from error
        raise


def adopted_instance_id(client: VastClient, label: str) -> int | None:
    """Return what this attempt actually created on vast.ai, if anything did."""
    existing = find_instance_by_label(client, label)
    if existing is None:
        return None
    value = existing.get("id")
    return value if isinstance(value, int) else None
