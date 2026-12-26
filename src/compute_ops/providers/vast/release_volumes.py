#!/usr/bin/env python3
# Read one Vast account's volumes for a release which a person decides.
"""Every name is returned, and a listing not read in full is never returned."""

from functools import partial
from typing import TYPE_CHECKING

from compute_ops.core.listed_volumes import ListedVolume
from compute_ops.providers.vast.report_inventory import call_error
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.volume_rows import read_volume_rows

if TYPE_CHECKING:
    from compute_ops.core.listed_volumes import VolumeListing
    from compute_ops.providers.vast.vast_client import VastClient


def _listed_volumes(client: VastClient) -> tuple[ListedVolume, ...]:
    """Return every volume with all its names, only from a fully read listing."""
    try:
        rows = read_volume_rows(client)
    except VastApiError as error:
        raise call_error(error) from None
    return tuple(ListedVolume(info.ref, names) for info, names in rows)


def volume_listing(client: VastClient) -> VolumeListing:
    """Compose the read port which a volume release judges; it sends only a GET."""
    return partial(_listed_volumes, client)
