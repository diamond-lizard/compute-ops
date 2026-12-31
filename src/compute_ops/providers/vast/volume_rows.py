#!/usr/bin/env python3
# Parse one Vast volume listing into rows with every name each one reports.
"""The whole listing is refused if any part of it cannot be used."""

from collections.abc import Mapping
from typing import TYPE_CHECKING, NamedTuple

from compute_ops.providers.base.call_kinds import CallKind
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_inventory import VolumeInfo
from compute_ops.providers.vast.api_call import ApiCall
from compute_ops.providers.vast.vast_errors import MalformedResponseError
from compute_ops.providers.vast.vast_payloads import records_under, whole_number_under
from compute_ops.providers.vast.vast_volumes import VOLUMES_PATH
from compute_ops.providers.vast.volume_names import volume_names
from compute_ops.providers.vast.wire_numbers import exact

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record

DESCRIPTION = "read Vast volume observations"


def _purchased_gb(value: object) -> int | None:
    """Return a row's own whole positive size, else None; never round a number."""
    space = exact(value)
    # Bounded before int(), which would expand a number such as 1e1000000.
    if space is None or not 0 < space < 1 << 63:
        return None
    size = int(space)
    return size if size == space else None


def _volume_info(record: Record, names: frozenset[str]) -> VolumeInfo:
    identifier = whole_number_under(record, "id", DESCRIPTION)
    if identifier <= 0:
        raise MalformedResponseError(DESCRIPTION, "invalid volume identifier")
    state = record.get("status")
    machine = record.get("machine_id")
    valid_machine = (
        isinstance(machine, int) and not isinstance(machine, bool) and machine > 0
    )
    return VolumeInfo(
        ref=ResourceId("vast", str(identifier)),
        label=next(iter(names)) if len(names) == 1 else None,
        state=state if isinstance(state, str) else None,
        size_gb=_purchased_gb(record.get("disk_space")),
        attached_instances=None,
        extras={"vast": {"machine_id": machine if valid_machine else None}},
    )


class VolumeRow(NamedTuple):
    """One listed volume: its observation, every name and its raw user list."""

    info: VolumeInfo
    names: frozenset[str]
    instances: object


def read_volume_rows(client: VastClient) -> list[VolumeRow]:
    """Return each unfiltered volume and its names; refuse partial or duplicate IDs.

    The observation's label is None when the names differ, so they are kept too.
    Its attachments are unknown: they also need the instance listing.
    """
    payload = client.perform(ApiCall(CallKind.READ, "GET", VOLUMES_PATH, DESCRIPTION))
    if isinstance(payload, Mapping) and payload.get("next_token") is not None:
        raise MalformedResponseError(DESCRIPTION, "unexpected volume cursor")
    rows: list[VolumeRow] = []
    for record in records_under(payload, "volumes", DESCRIPTION):
        names = volume_names(record)
        info = _volume_info(record, names)
        rows.append(VolumeRow(info, names, record.get("instances")))
    if len({row.info.ref for row in rows}) != len(rows):
        raise MalformedResponseError(DESCRIPTION, "duplicate volume identifier")
    return rows
