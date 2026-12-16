"""List live resources, their costs and how to reach recorded instances."""

from typing import TYPE_CHECKING

from vast_engine.config_schema import GenericConfig
from vast_engine.cost_report import cost_fields
from vast_engine.identity import ResourceId
from vast_engine.native_ids import native_text
from vast_engine.reconcile_sources import INSTANCE
from vast_engine.reconcile_types import Reconciliation
from vast_engine.retrieval import instance_commands
from vast_engine.vast_client import VastClient
from vast_engine.vast_instances import get_instance

if TYPE_CHECKING:
    from vast_engine.reconcile_types import ResourceView
    from vast_engine.usable_known_hosts import PinLookup


def status_rows(
    client: VastClient,
    full: GenericConfig,
    report: Reconciliation,
    pins: PinLookup,
    now: float,
) -> list[dict[str, object]]:
    """Return one row per live resource; instances say what they cost so far.

    Nothing here writes or takes the writer lock: the report came from a
    guarded read, and the connection data is read under a shared grant.
    """
    rows: list[dict[str, object]] = []
    for view in report.live:
        row: dict[str, object] = {"label": view.label, "machine_id": view.machine_id}
        if view.kind == INSTANCE and view.vast_id is not None:
            row.update(instance_status(client, full, pins, view, now))
        rows.append(row)
    return rows


def instance_status(
    client: VastClient,
    full: GenericConfig,
    pins: PinLookup,
    view: ResourceView,
    now: float,
) -> dict[str, object]:
    """Return cost and reach information from a single instance read.

    The price is the accepted one on record, if any; a manual or unrecorded
    instance has none and shows none.
    """
    if view.vast_id is None:
        return {}
    record = get_instance(client, view.vast_id)
    if record is None:
        return {"note": "vast.ai no longer lists this instance"}
    row = cost_fields(view.rate, record, now)
    identity = ResourceId(pins.proof.provider, native_text(view.vast_id))
    row.update(instance_commands(full, pins, identity, record))
    return row
