"""Assembling the status listing: what is live, what it costs, how to reach it.

One row per live resource. Every row names its machine, because that is what
decides where a cached volume can be used again; an instance's row also says
what it has cost so far and gives the commands that reach it and copy its
latest run's output back.
"""

from collections.abc import Sequence
from pathlib import Path

from vast_engine.config_schema import GenericConfig
from vast_engine.cost_report import accepted_price, cost_fields
from vast_engine.reconcile_sources import INSTANCE
from vast_engine.reconcile_types import Reconciliation
from vast_engine.retrieval import instance_commands
from vast_engine.vast_client import VastClient
from vast_engine.vast_instances import get_instance


def status_rows(
    client: VastClient,
    full: GenericConfig,
    report: Reconciliation,
    areas: Sequence[Path],
    now: float,
) -> list[dict[str, object]]:
    """Return one row per live resource; instances say what they cost so far."""
    rows: list[dict[str, object]] = []
    for view in report.live:
        row: dict[str, object] = {"label": view.label, "machine_id": view.machine_id}
        if view.kind == INSTANCE and view.vast_id is not None:
            row.update(instance_status(client, full, areas, view.vast_id, now))
        rows.append(row)
    return rows


def instance_status(
    client: VastClient,
    full: GenericConfig,
    areas: Sequence[Path],
    instance_vast_id: int,
    now: float,
) -> dict[str, object]:
    """Return one instance's cost and its commands, from a single read."""
    record = get_instance(client, instance_vast_id)
    if record is None:
        return {"note": "vast.ai no longer lists this instance"}
    row = cost_fields(accepted_price(areas, instance_vast_id), record, now)
    row.update(instance_commands(full, areas, instance_vast_id, record))
    return row
