#!/usr/bin/env python3
# Read a volume's own name from whichever field vast.ai reports it in.
"""Reading a volume's own name out of whichever field vast.ai reports it in."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_payloads import Record

NAME_FIELDS = ("name", "label", "volume_name")


def volume_name(volume: Record) -> str | None:
    """Return whichever field vast.ai reports a volume's own name in, if any."""
    for field in NAME_FIELDS:
        value = volume.get(field)
        if isinstance(value, str) and value:
            return value
    return None
