"""Creating, listing and deleting vast.ai persistent volumes.

A volume is physically tied to the machine it was created on and cannot move, so
which machine one sits on is part of what is read back about it.

vast.ai answers a creation with the volume's *name*, ``V.<id>``, and no
identifier field, so the number read from it counts only once the listing shows
that volume under the name that was sent.
"""

from typing import TYPE_CHECKING

from compute_ops.providers.base.call_kinds import CallKind
from compute_ops.providers.vast.api_call import ApiCall
from compute_ops.providers.vast.mutation_responses import delete_once
from compute_ops.providers.vast.volume_create_reply import volume_create_reply
from compute_ops.providers.vast.volume_records import whole_records

if TYPE_CHECKING:
    from compute_ops.providers.vast.mutation_responses import DeleteResponse
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record

VOLUMES_PATH = "/api/v0/volumes/"


def create_volume(
    client: VastClient,
    offer_id: int,
    size_gb: int,
    name: str | None = None,
) -> int | None:
    """Create one volume from a volume offer; return the ID its reply names.

    None means an affirmed create whose reply names no ID.

    Treated as cautiously as creating an instance: a volume costs storage from
    the moment it exists, so an unclear outcome is reported rather than retried.
    """
    return create_volume_reply(client, offer_id, size_gb, name)[0]


def create_volume_reply(
    client: VastClient,
    offer_id: int,
    size_gb: int,
    name: str | None = None,
) -> tuple[int | None, str]:
    """As ``create_volume``, with the whole reply text for the operator alone."""
    description = f"create a {size_gb}GiB volume from volume offer {offer_id}"
    payload: dict[str, object] = {"id": offer_id, "size": size_gb}
    if name is not None:
        payload["name"] = name
    call = ApiCall(CallKind.CREATE, "PUT", VOLUMES_PATH, description, payload=payload)
    return volume_create_reply(client, call)


def list_volumes(
    client: VastClient, description: str = "list your volumes"
) -> list[Record]:
    """Return every volume on the account, or raise; see ``whole_records``."""
    call = ApiCall(CallKind.READ, "GET", VOLUMES_PATH, description)
    return whole_records(client.perform(call), description)


def find_volume(client: VastClient, volume_id: int) -> Record | None:
    """Return one volume from the account listing, or None if it is not there.

    There is no endpoint for a single volume, so this reads the listing. A
    volume that is absent is an ordinary answer --- it may simply have been
    deleted --- and so is reported as None rather than as a failure.
    """
    return next(
        (volume for volume in list_volumes(client) if volume.get("id") == volume_id),
        None,
    )


def destroy_volume(client: VastClient, volume_id: int) -> DeleteResponse:
    """Delete one volume, deliberately and irreversibly.

    vast.ai refuses while any instance is still using it, which is reported as
    the refusal it is rather than worked around.
    """
    description = f"delete volume {volume_id}"
    call = ApiCall(
        CallKind.DESTROY,
        "DELETE",
        VOLUMES_PATH,
        description,
        payload={"id": volume_id},
    )
    return delete_once(client, call)
