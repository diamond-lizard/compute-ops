"""Finding out what a creation attempt actually did, when it could not be told.

An attempt's own identifier lives in the label it gave whatever it created, so
the account itself can be asked what exists under that label. That is the only
honest way to resolve an outcome that was lost to a broken connection: adopt
what is genuinely there, rather than create a second one and pay twice.

Where the account cannot answer that question --- vast.ai reporting volumes
without any name at all would be such a case --- this says so rather than
reporting an absence it cannot actually vouch for.
"""

from vast_engine.vast_client import VastClient
from vast_engine.vast_instance_listing import list_instances
from vast_engine.vast_payloads import Record
from vast_engine.vast_volumes import list_volumes

NAME_FIELDS = ("name", "label", "volume_name")


class LabelNotVisibleError(Exception):
    """Raised when the account has volumes but reports no name for any of them.

    Absence of a name is not absence of the volume: without a name there is no
    way to tell whether one of them is the one an interrupted attempt created.
    """

    def __init__(self, label: str, volume_count: int) -> None:
        """Record what was being looked for, and how much could not be told apart."""
        self.label = label
        self.volume_count = volume_count
        message = (
            f"cannot tell whether {label} is among your {volume_count} volumes: "
            f"vast.ai reported no name for any of them. Check your account "
            f"directly before creating another volume"
        )
        super().__init__(message)


def find_instance_by_label(client: VastClient, label: str) -> Record | None:
    """Return the instance carrying a label, or None when there is none."""
    found = list_instances(client, {"label": {"eq": label}})
    return found[0] if found else None


def find_volume_by_label(client: VastClient, label: str) -> Record | None:
    """Return the volume carrying a label as its name, or None when there is none."""
    volumes = list_volumes(client)
    named = [volume for volume in volumes if volume_name(volume) is not None]
    match = next((volume for volume in named if volume_name(volume) == label), None)
    if match is None and volumes and not named:
        raise LabelNotVisibleError(label, len(volumes))
    return match


def volume_name(volume: Record) -> str | None:
    """Return whichever field vast.ai reports a volume's own name in, if any."""
    for field in NAME_FIELDS:
        value = volume.get(field)
        if isinstance(value, str) and value:
            return value
    return None


def settled_identifier(client: VastClient, label: str) -> int | None:
    """Return the volume's identifier, or None where it cannot be established.

    An account whose volumes carry no name at all cannot be searched by label;
    that is reported as an identifier not known rather than as an absent volume,
    since one may well have been created.
    """
    try:
        return adopted_volume_id(client, label)
    except LabelNotVisibleError:
        return None


def adopted_volume_id(client: VastClient, label: str) -> int | None:
    """Return the identifier of the volume carrying a label, if it can be told."""
    existing = find_volume_by_label(client, label)
    if existing is None:
        return None
    value = existing.get("id")
    return value if isinstance(value, int) else None
