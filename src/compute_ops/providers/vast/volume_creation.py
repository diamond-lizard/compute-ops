"""Creating a persistent volume with its attempt recorded before the call.

A volume costs storage from the moment it exists, and is tied for good to the
machine it was created on, so it is created as carefully as an instance: the
exact terms first, then the call, then the account itself asked what came of it.

vast.ai answers a creation with a name and no identifier, so the identifier is
looked up afterwards by that name, once, and only one exact match is adopted.
Where it cannot be established, the attempt is left plainly unclear for
reconciliation to surface, rather than inventing an identifier or resending.
"""

from typing import TYPE_CHECKING

from compute_ops.providers.vast.adoption import adopted_volume_id
from compute_ops.providers.vast.creation_recheck import recheck
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.vast_volumes import create_volume

if TYPE_CHECKING:
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.resources import Resource
    from compute_ops.providers.vast.vast_client import VastClient


class UnidentifiedVolumeError(Exception):
    """Raised when a volume may exist but exactly one could not be identified."""

    def __init__(self, label: str) -> None:
        """Record which label could not be matched to exactly one volume."""
        self.label = label
        message = (
            f"cannot tell which volume {label} created, if any. The attempt is "
            f"kept as unclear and nothing was sent again: check your vast.ai "
            f"account directly before renting anything else"
        )
        super().__init__(message)


def create_labelled_volume(
    client: VastClient,
    run: RentalRun,
    offer_id: int,
    size_gb: int,
) -> Resource:
    """Create one volume from one capacity offer, carefully and once only."""
    label = run.attempt.label
    failure: VastApiError | None = None
    try:
        create_volume(client, offer_id, size_gb, label)
    except VastApiError as error:
        failure = error
    found = recheck(run, lambda: adopted_volume_id(client, label))
    if found is not None:
        return run.confirm(found)
    if failure is not None:
        raise failure
    raise UnidentifiedVolumeError(label)
