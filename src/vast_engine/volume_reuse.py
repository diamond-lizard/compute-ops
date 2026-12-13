"""Which volumes a workflow actually has, according to vast.ai rather than notes.

Only this workflow's own records are read, and only ever from its own state
area, so the development and production workflows can never end up sharing a
volume: neither can even see what the other created.

Every record is then confirmed against vast.ai before it is treated as usable,
because the local record is a convenience and the account is the truth. Where
vast.ai cannot be reached to confirm it, that is reported as undetermined rather
than quietly answered from the record --- guessing "gone" would create a second
volume, and guessing "there" would attach one that is not.
"""

from pathlib import Path

from vast_engine.record_store import list_records
from vast_engine.state_records import VolumeRecord
from vast_engine.vast_client import VastClient
from vast_engine.vast_errors import VastApiError
from vast_engine.vast_volumes import list_volumes


class ReuseUndeterminedError(Exception):
    """Raised when vast.ai could not say whether a volume still exists.

    Neither answer may be assumed: creating a second volume costs money for
    storage nobody wanted, and attaching one that has gone fails a rental that
    has already been paid for.
    """

    def __init__(self, state_dir: Path, reason: str) -> None:
        """Record whose volumes could not be confirmed, and why not."""
        self.state_dir = state_dir
        message = (
            f"cannot tell which volumes still exist: vast.ai could not be "
            f"reached to confirm what {state_dir} records. Nothing has been "
            f"created or attached: {reason}"
        )
        super().__init__(message)


def existing_volumes(client: VastClient, state_dir: Path) -> list[VolumeRecord]:
    """Return this workflow's volumes that vast.ai confirms it still has."""
    recorded = list_records(state_dir, VolumeRecord)
    if not recorded:
        return []
    live = live_volume_ids(client, state_dir)
    return [volume for volume in recorded if volume.vast_id in live]


def live_volume_ids(client: VastClient, state_dir: Path) -> set[int]:
    """Return the identifiers of the volumes the account actually holds."""
    try:
        volumes = list_volumes(client)
    except VastApiError as error:
        raise ReuseUndeterminedError(state_dir, str(error)) from error
    found: set[int] = set()
    for volume in volumes:
        identifier = volume.get("id")
        if isinstance(identifier, int) and not isinstance(identifier, bool):
            found.add(identifier)
    return found
