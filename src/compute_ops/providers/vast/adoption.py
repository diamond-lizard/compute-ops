"""Finding out what a creation attempt actually did, when it could not be told.

An attempt's own identifier lives in the label it gave whatever it created, so
the account itself can be asked what exists under that label. That is the only
honest way to resolve an outcome that was lost to a broken connection: adopt
what is genuinely there, rather than create a second one and pay twice.

Only an exact, unique match is ever adopted. Where the account cannot answer
the question reliably --- a listing in which some volumes carry no name at all,
or in which several carry the label --- this says so rather than reporting an
absence or a match it cannot actually vouch for.
"""

from typing import TYPE_CHECKING

from compute_ops.core.label_visibility import LabelNotVisibleError
from compute_ops.core.native_ids import native_text
from compute_ops.providers.vast.vast_instance_listing import list_instances
from compute_ops.providers.vast.vast_volumes import list_volumes

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record

NAME_FIELDS = ("name", "label", "volume_name")


def find_instance_by_label(client: VastClient, label: str) -> Record | None:
    """Return the one instance carrying exactly this label, or None.

    None also covers a listing that cannot vouch for itself: an entry without
    a label, or several carrying this one.
    """
    found = list_instances(client, {"label": {"eq": label}})
    if not all(isinstance(item.get("label"), str) for item in found):
        return None
    return unique(found, label, lambda item: item.get("label"))


def find_volume_by_label(client: VastClient, label: str) -> Record | None:
    """Return the one volume named exactly this, or None when there is none."""
    volumes = list_volumes(client)
    if any(volume_name(volume) is None for volume in volumes):
        raise LabelNotVisibleError(label, len(volumes))
    return unique(volumes, label, volume_name)


def unique(
    records: Sequence[Record],
    label: str,
    name_of: Callable[[Record], object],
) -> Record | None:
    """Return the only record whose name is exactly the label, if there is one."""
    matches = [record for record in records if name_of(record) == label]
    return matches[0] if len(matches) == 1 else None


def volume_name(volume: Record) -> str | None:
    """Return whichever field vast.ai reports a volume's own name in, if any."""
    for field in NAME_FIELDS:
        value = volume.get(field)
        if isinstance(value, str) and value:
            return value
    return None


def adopted_instance_id(client: VastClient, label: str) -> str | None:
    """Return the identifier of the one instance carrying a label, if any."""
    return identifier_of(find_instance_by_label(client, label))


def adopted_volume_id(client: VastClient, label: str) -> str | None:
    """Return the identifier of the one volume carrying a label, if it can be told."""
    return identifier_of(find_volume_by_label(client, label))


def identifier_of(record: Record | None) -> str | None:
    """Return a record's whole-number identifier as opaque text, if it has one."""
    value = None if record is None else record.get("id")
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return native_text(value)
