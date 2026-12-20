"""Which volumes the one selected state root has, according to vast.ai.

Only the recorded volumes of the one selected root are considered, and only
those with no unresolved deletion or reserved rental, so two roots can never end
up sharing a volume: neither can even see what the other created.

Every recorded volume is then confirmed against vast.ai before it is treated as
usable, and its machine comes from that listing alone: the local record is a
convenience and the account is the truth. Where vast.ai cannot be reached to
confirm it, that is reported as undetermined rather than quietly answered from
the record --- guessing "gone" would create a second volume, and guessing
"there" would attach one that is not.
"""

from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_text
from compute_ops.core.state.bindings import require_proof
from compute_ops.core.volume_recorded import reusable_volumes
from compute_ops.core.volume_view import ExistingVolume
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.vast_volumes import list_volumes

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.vast.vast_client import VastClient


class ReuseUndeterminedError(Exception):
    """Raised when vast.ai could not say whether a volume still exists.

    Neither answer may be assumed: creating a second volume costs money for
    storage nobody wanted, and attaching one that has gone fails a rental that
    has already been paid for.
    """

    def __init__(self, root: Path, reason: str) -> None:
        """Record whose volumes could not be confirmed, and why not."""
        self.root = root
        message = (
            f"cannot tell which volumes still exist: vast.ai could not be "
            f"reached to confirm what {root} records. Nothing has been "
            f"created or attached: {reason}"
        )
        super().__init__(message)


def existing_volumes(client: VastClient, access: StateAccess) -> list[ExistingVolume]:
    """Return the selected root's volumes that vast.ai confirms it still has."""
    recorded = reusable_volumes(access.root, require_proof(access.verify()))
    if not recorded:
        return []
    placed = live_machines(client, access.root)
    return [
        ExistingVolume(identity, placed[identity.native_id])
        for identity in recorded
        if identity.native_id in placed
    ]


def live_machines(client: VastClient, root: Path) -> dict[str, int]:
    """Return the machine of every volume the account actually holds."""
    try:
        volumes = list_volumes(client)
    except VastApiError as error:
        raise ReuseUndeterminedError(root, str(error)) from error
    found: dict[str, int] = {}
    for volume in volumes:
        identifier, machine = whole(volume.get("id")), whole(volume.get("machine_id"))
        if identifier is not None and machine is not None:
            found[native_text(identifier)] = machine
    return found


def whole(value: object) -> int | None:
    """Return a whole number as reported, or None for anything else."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value
