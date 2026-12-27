#!/usr/bin/env python3
# Imported by forgetting: what its questions say it removes and leaves behind.
"""Words only; nothing here reads or writes state."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.core.state.unseen_instances import UnseenInstance
    from compute_ops.providers.base.identity import ResourceId


def kept_volume(
    attached: ResourceId | None, *, fresh: bool, command: str
) -> str | None:
    """Say what happens to the volume of a discarded instance record.

    Only a volume made for that instance comes with a command to delete it.
    """
    if attached is None:
        return None
    volume = f"{attached.provider}:{attached.native_id}"
    if not fresh:
        return f"volume {volume} was attached to it and is kept"
    return (
        f"volume {volume} is kept. Once you have checked that the instance is not "
        f"using it, delete it with '{command} destroy-volume {volume}'"
    )


def describe_unseen(
    unseen: UnseenInstance, recorded: Sequence[str], command: str, warning: str
) -> str:
    """Return what forgetting an instance the provider never showed risks.

    ``warning`` says what the API key may hide, or is empty.
    """
    listing = "\n".join(f"  - {item}" for item in recorded)
    fresh = unseen.fresh_volume is not None
    volume = kept_volume(unseen.volume, fresh=fresh, command=command)
    linked = "" if volume is None else f"Linked {volume}.\n"
    return (
        f"The provider has never shown {unseen}.\n"
        "Check the provider's console before agreeing. Not listed proves nothing: "
        "the instance may still exist and be billing, and forgetting it lets new "
        f"rentals start.\nForgetting it removes:\n{listing}\n"
        "Its rental attempt, ID and label stay on record. Nothing is destroyed.\n"
        f"{linked}{warning}"
    ).rstrip()


def describe(qualified: str, recorded: Sequence[str], warning: str) -> str:
    """Return what will be forgotten, and what forgetting means."""
    listing = "\n".join(f"  - {item}" for item in recorded)
    return (
        f"Forgetting {qualified} removes:\n{listing}\n"
        "reconcile stops reporting them; if a cache lived on such a volume, "
        "the next rental on that machine starts cold.\n"
        f"{warning}"
    ).rstrip()
