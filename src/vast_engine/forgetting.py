"""Forgetting records of resources vast.ai no longer has, deliberately.

Reconciliation reports a record whose resource has vanished for as long as
the record is kept, and that is right: a silent disappearance is exactly
what the check exists to surface. Once the operator has seen the report and
decided the record teaches nothing worth keeping, this discards it.

Two refusals guard the discard. While vast.ai still lists the identifier,
forgetting would erase bookkeeping about something real that is costing
money; an account that cannot be reached is a question, not an answer.
"""

from collections.abc import Sequence
from pathlib import Path

from vast_engine.confirmation import Confirmation, confirmed
from vast_engine.reconcile_sources import whole
from vast_engine.stale_records import describe, discard_all, find_stale
from vast_engine.vast_client import VastClient
from vast_engine.vast_instance_listing import list_instances
from vast_engine.vast_volumes import list_volumes


class NothingRecordedError(Exception):
    """Raised when neither workflow's records mention the identifier."""

    def __init__(self, vast_id: int) -> None:
        """Record the identifier nothing was found for."""
        super().__init__(f"no local record mentions {vast_id}")


class StillOnAccountError(Exception):
    """Raised when vast.ai still lists what was asked to forget."""

    def __init__(self, kind: str, vast_id: int) -> None:
        """Record which kind of resource vast.ai still holds."""
        super().__init__(
            f"vast.ai still lists {kind} {vast_id}; forgetting the local "
            f"record would hide something real. Destroy it first if that is "
            f"what you want"
        )


class ForgetDeclinedError(Exception):
    """Raised when what would be forgotten was shown and not confirmed."""

    def __init__(self) -> None:
        """Refuse with the same plain wording every refusal carries."""
        super().__init__("nothing was confirmed; no record was forgotten")


def forget_records(
    client: VastClient,
    state_dirs: Sequence[Path],
    vast_id: int,
    confirmation: Confirmation,
) -> list[str]:
    """Discard every local record of one identifier, once shown and agreed."""
    require_absent(client, vast_id)
    recorded = find_stale(state_dirs, vast_id)
    if not recorded:
        raise NothingRecordedError(vast_id)
    action = f"forget what is recorded about {vast_id}"
    if not confirmed(action, describe(vast_id, recorded), confirmation):
        raise ForgetDeclinedError
    discard_all(state_dirs, vast_id)
    return recorded


def require_absent(client: VastClient, vast_id: int) -> None:
    """Refuse while vast.ai still lists anything under this identifier."""
    for record in list_instances(client):
        if whole(record, "id") == vast_id:
            kind = "instance"
            raise StillOnAccountError(kind, vast_id)
    for record in list_volumes(client):
        if whole(record, "id") == vast_id:
            kind = "volume"
            raise StillOnAccountError(kind, vast_id)
