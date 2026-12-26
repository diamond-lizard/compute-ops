#!/usr/bin/env python3
# Read a volume's own name from whichever field vast.ai reports it in.
"""Reading a volume's own name out of whichever field vast.ai reports it in."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_payloads import Record

NAME_FIELDS = ("name", "label", "volume_name")


def volume_names(volume: Record) -> frozenset[str]:
    """Return every non-empty name that any field reports for a volume."""
    return frozenset(
        value
        for field in NAME_FIELDS
        if isinstance(value := volume.get(field), str) and value
    )
