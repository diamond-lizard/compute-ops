"""Reading the provider's side of the comparison: what the account holds.

Only resources carrying the selected tool's complete label are included.
The local side comes from the guarded state, never from here.
"""

from typing import TYPE_CHECKING

from compute_ops.core.labels import parse_label
from compute_ops.core.native_ids import NativeIdError, native_text
from compute_ops.core.reconcile_types import ResourceView
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.vast_instance_listing import list_instances
from compute_ops.providers.vast.vast_volumes import list_volumes
from compute_ops.providers.vast.volume_names import volume_name

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record

NO_IDENTIFIER = "vast.ai listed a labelled resource without an identifier"


def live_resources(
    client: VastClient, provider: str, prefix: str
) -> list[ResourceView]:
    """Return everything on the account that carries this tool's own label.

    A labelled row without a whole-number identifier cannot be told apart from
    a record, so the listing is refused rather than guessed at.
    """
    instances = [
        as_view(provider, ResourceKind.INSTANCE, str(record.get("label", "")), record)
        for record in list_instances(client)
        if parse_label(prefix, str(record.get("label", ""))) is not None
    ]
    volumes = [
        as_view(provider, ResourceKind.VOLUME, volume_name(record) or "", record)
        for record in list_volumes(client)
        if parse_label(prefix, volume_name(record) or "") is not None
    ]
    return instances + volumes


def as_view(
    provider: str, kind: ResourceKind, label: str, record: Record
) -> ResourceView:
    """Return one of vast.ai's records as the small view compared against."""
    try:
        native = native_text(record.get("id"))
    except NativeIdError:
        raise StateError(NO_IDENTIFIER) from None
    return ResourceView(
        kind,
        label,
        ResourceId(provider, native),
        whole(record, "machine_id"),
    )


def whole(record: Record, key: str) -> int | None:
    """Return a whole-number field, or None where vast.ai reported none."""
    value = record.get(key)
    return value if isinstance(value, int) and not isinstance(value, bool) else None
