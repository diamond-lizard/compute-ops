#!/usr/bin/env python3
# List Vast volume rows which differ only in the raw size each one reports.
"""The listing is raw text, so a size keeps the exact form the wire gave it."""

from typing import TYPE_CHECKING

from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from compute_ops.providers.vast.volume_inventory import list_volume_info

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_inventory import VolumeInfo


def listed(*sizes: str) -> list[VolumeInfo]:
    """List one row per raw JSON size; an empty text leaves the field out."""
    rows = ",".join(
        f'{{"id":{number}{f',"disk_space":{size}' if size else ""}}}'
        for number, size in enumerate(sizes, 1)
    )
    transport = ScriptedTransport([ok(f'{{"volumes":[{rows}]}}')])
    return list_volume_info(scripted_client(transport))
