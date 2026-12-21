"""Reading the provider's side of the comparison: what the account holds.

Only resources carrying the selected tool's complete label are included.
The local side comes from the guarded state, never from here.
"""

from typing import TYPE_CHECKING

from compute_ops.core.labels import parse_label
from compute_ops.core.reconcile_types import ResourceView
from compute_ops.core.state.schema import StateError
from compute_ops.providers.vast.vast_instance_listing import list_instances
from compute_ops.providers.vast.vast_volumes import list_volumes
from compute_ops.providers.vast.volume_names import volume_name

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record

INSTANCE = "instance"
VOLUME = "volume"


def live_resources(client: VastClient, prefix: str) -> list[ResourceView]:
    """Return everything on the account that carries this tool's own label.

    A labelled row without a whole-number identifier cannot be told apart from
    a record, so the listing is refused rather than guessed at.
    """
    instances = [
        as_view(INSTANCE, str(record.get("label", "")), record)
        for record in list_instances(client)
        if parse_label(prefix, str(record.get("label", ""))) is not None
    ]
    volumes = [
        as_view(VOLUME, volume_name(record) or "", record)
        for record in list_volumes(client)
        if parse_label(prefix, volume_name(record) or "") is not None
    ]
    found = instances + volumes
    if any(view.vast_id is None for view in found):
        message = "vast.ai listed a labelled resource without an identifier"
        raise StateError(message)
    return found


def as_view(kind: str, label: str, record: Record) -> ResourceView:
    """Return one of vast.ai's records as the small view compared against."""
    return ResourceView(
        kind=kind,
        label=label,
        vast_id=whole(record, "id"),
        machine_id=whole(record, "machine_id"),
    )


def whole(record: Record, key: str) -> int | None:
    """Return a whole-number field, or None where vast.ai reported none."""
    value = record.get(key)
    return value if isinstance(value, int) and not isinstance(value, bool) else None
