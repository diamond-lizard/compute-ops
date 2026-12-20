"""Creating, inspecting and destroying vast.ai instances.

Creating one costs money the moment it succeeds, which is why it is the one call
here treated as a creation: a transient failure of any kind leaves its outcome
genuinely unclear rather than being tried again.

Nothing here destroys anything as a side effect of anything else. Destroying is
its own function, called deliberately, and never part of recovering from a
failure.
"""

from typing import TYPE_CHECKING

from compute_ops.providers.base.call_kinds import CallKind
from compute_ops.providers.vast.api_call import ApiCall
from compute_ops.providers.vast.mutation_responses import (
    delete_once,
    instance_create_id,
)
from compute_ops.providers.vast.vast_payloads import (
    Record,
    optional_record_under,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from compute_ops.providers.vast.mutation_responses import DeleteResponse
    from compute_ops.providers.vast.vast_client import VastClient

INSTANCES_PATH = "/api/v0/instances/"
OFFERS_PATH = "/api/v0/asks/"


def create_instance(
    client: VastClient,
    offer_id: int,
    shape: Mapping[str, object],
) -> int:
    """Accept one named offer, returning the new instance's identifier.

    The offer accepted is the offer named, never re-searched or substituted, so
    which machine and which price were agreed to is never in doubt. vast.ai
    answers with the identifier under `new_contract` rather than under `id`.
    """
    description = f"create an instance from offer {offer_id}"
    call = ApiCall(
        CallKind.CREATE,
        "PUT",
        f"{OFFERS_PATH}{offer_id}/",
        description,
        payload=dict(shape),
    )
    return instance_create_id(client, call)


def get_instance(client: VastClient, instance_id: int) -> Record | None:
    """Return what vast.ai currently says about one instance, or None.

    An instance that exists arrives as a single record under the plural
    key `instances`; an identifier nothing answers for arrives as that
    same key set to null. Vanishing is an ordinary end here --- the
    account can drop an instance outside this system's control --- so
    absence comes back as None rather than as a failure, while any other
    shape stays a malformed answer worth reporting loudly.
    """
    description = f"look up instance {instance_id}"
    call = ApiCall(
        CallKind.READ,
        "GET",
        f"{INSTANCES_PATH}{instance_id}/",
        description,
    )
    return optional_record_under(client.perform(call), "instances", description)


def destroy_instance(client: VastClient, instance_id: int) -> DeleteResponse:
    """Destroy one instance, deliberately and irreversibly."""
    description = f"destroy instance {instance_id}"
    call = ApiCall(
        CallKind.DESTROY,
        "DELETE",
        f"{INSTANCES_PATH}{instance_id}/",
        description,
    )
    return delete_once(client, call)
