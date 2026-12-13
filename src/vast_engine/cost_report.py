"""What an instance has cost so far, said wherever live resources are reported.

The estimate pairs the price accepted at rental with how long vast.ai itself
says the instance has been running --- the account's own state, not local
bookkeeping, is what is actually being charged for. The result covers the
instance alone; storage for a persistent volume is billed separately.

Where an input is missing --- no workflow's record names the accepted offer,
or vast.ai reports no start time --- that part is left out rather than
estimated rather than invented, bandwidth terms included: quoted beside an
estimate only when that record itself publishes them.
"""

from collections.abc import Sequence
from pathlib import Path

from vast_engine.costs import describe_cost, elapsed_hours
from vast_engine.reconcile_sources import INSTANCE, claiming
from vast_engine.reconcile_types import ResourceView
from vast_engine.vast_client import VastClient
from vast_engine.vast_instances import get_instance
from vast_engine.vast_payloads import Record, optional_number


def started_at(record: Record) -> float | None:
    """Return when vast.ai says an instance started, or None where it does not."""
    value = record.get("start_date")
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def accepted_price(areas: Sequence[Path], instance_vast_id: int) -> float | None:
    """Return the offer price accepted at rental, from whoever claims the instance.

    Either workflow's record may hold it; neither is asked to vouch for the
    instance still existing, which is reconciliation's question to settle.
    """
    claimed = claiming(areas, instance_vast_id)
    return None if claimed is None else claimed[1].price_per_hour


def cost_fields(
    price_per_hour: float | None,
    record: Record,
    now: float,
) -> dict[str, object]:
    """Return the accepted price and cost-so-far fields shown for one instance."""
    if price_per_hour is None:
        return {}
    started = started_at(record)
    if started is None:
        return {"price_per_hour": price_per_hour}
    return {
        "price_per_hour": price_per_hour,
        "cost_estimate": describe_cost(
            price_per_hour, elapsed_hours(started, now),
            inet_down_cost=optional_number(record, "inet_down_cost"),
            inet_up_cost=optional_number(record, "inet_up_cost"),
        ),
    }


def money(price_per_hour: object) -> str:
    """Return an hourly price as display text, or a dash where unknown."""
    if isinstance(price_per_hour, bool) or not isinstance(
        price_per_hour, int | float
    ):
        return "-"
    return f"${price_per_hour:.3f}/h"


def entry_of(view: ResourceView) -> dict[str, object]:
    """Return one resource as the identifying fields a listing shows."""
    return {
        "kind": view.kind,
        "label": view.label,
        "machine_id": view.machine_id,
        "vast_id": view.vast_id,
    }


def live_costings(
    client: VastClient,
    areas: Sequence[Path],
    views: Sequence[ResourceView],
    now: float,
) -> list[dict[str, object]]:
    """Return every live resource with its machine and, where known, its cost."""
    entries: list[dict[str, object]] = []
    for view in views:
        entry = entry_of(view)
        if view.kind == INSTANCE and view.vast_id is not None:
            record = get_instance(client, view.vast_id)
            if record is not None:
                entry.update(
                    cost_fields(accepted_price(areas, view.vast_id), record, now)
                )
        entries.append(entry)
    return entries
