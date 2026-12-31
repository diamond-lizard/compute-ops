#!/usr/bin/env python3
# Look one exact name up among the Vast volumes, checking every name a row has.
"""A listing read whole shows absence; a failed or cut-short one shows nothing."""

from typing import TYPE_CHECKING

from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
    Unlabelled,
)
from compute_ops.providers.vast.vast_errors import MalformedResponseError, VastApiError
from compute_ops.providers.vast.volume_rows import read_volume_rows

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_inventory import VolumeInfo
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.volume_rows import VolumeRow


def find_volume_info(
    client: VastClient, label: str, machine_id: int | None = None
) -> LookupResult[VolumeInfo]:
    """Return the only volume which carries the name, on ``machine_id`` if given.

    Other volumes without a name do not stand in the way of one match; with no
    match they are named. A missing match does not prove that a create made
    nothing.
    """
    try:
        rows = read_volume_rows(client)
    except MalformedResponseError:
        return Inconclusive.INCOMPLETE_INVENTORY
    except VastApiError:
        return Inconclusive.FAILED_READ
    named = [row.info for row in rows if label in row.names]
    if len(named) > 1:
        return Inconclusive.AMBIGUOUS_MATCH
    return _sole(named[0], label, machine_id) if named else _none(rows)


def _sole(
    found: VolumeInfo, label: str, machine_id: int | None
) -> LookupResult[VolumeInfo]:
    """Judge the one row carrying the name: its other names and its machine."""
    if found.label != label:
        return Inconclusive.LABELS_UNAVAILABLE
    if machine_id is not None and found.extras["vast"]["machine_id"] != machine_id:
        return Inconclusive.AMBIGUOUS_MATCH
    return ExactMatch(found)


def _none(rows: list[VolumeRow]) -> LookupResult[VolumeInfo]:
    """Name the volumes which could still be the one; without any, none matched."""
    hidden = tuple(row.info.ref.native_id for row in rows if row.info.label is None)
    return Unlabelled(hidden, ResourceKind.VOLUME) if hidden else CompleteNegative()
