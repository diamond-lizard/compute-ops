"""Reading the provider's side of the comparison: what the account holds.

Only resources carrying speakjump-ops's own label are read from the account, so
nothing else the operator runs there is ever reported on, let alone acted upon.
The local side comes from the guarded state, never from here.
"""

from typing import TYPE_CHECKING

from vast_engine.adoption import volume_name
from vast_engine.labels import is_ours
from vast_engine.reconcile_types import ResourceView
from vast_engine.state.schema import StateError
from vast_engine.vast_instance_listing import list_instances
from vast_engine.vast_volumes import list_volumes

if TYPE_CHECKING:
    from vast_engine.vast_client import VastClient
    from vast_engine.vast_payloads import Record

INSTANCE = "instance"
VOLUME = "volume"


def live_resources(client: VastClient) -> list[ResourceView]:
    """Return everything on the account that carries this tool's own label.

    A labelled row without a whole-number identifier cannot be told apart from
    a record, so the listing is refused rather than guessed at.
    """
    instances = [
        as_view(INSTANCE, str(record.get("label", "")), record)
        for record in list_instances(client)
        if is_ours(str(record.get("label", "")))
    ]
    volumes = [
        as_view(VOLUME, volume_name(record) or "", record)
        for record in list_volumes(client)
        if is_ours(volume_name(record) or "")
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
