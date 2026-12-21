"""Estimate instance costs from the accepted price and provider start time.

Chargeable time comes from the provider rather than local bookkeeping. The
accepted hourly rate is an exact decimal on record: the estimate multiplies it
exactly, and it is converted to a float only for the reported price field. A
resource without accepted terms has no price, which is unknown, never zero.
Omit estimates when an input is missing and show bandwidth terms only if
published; a published zero rate is shown, an absent one is not. Persistent
volume storage is billed separately.
"""

from typing import TYPE_CHECKING

from compute_ops.core.costs import describe_cost, elapsed_hours
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.restored_status import observe_instance

if TYPE_CHECKING:
    from collections.abc import Sequence
    from decimal import Decimal

    from compute_ops.core.reconcile_types import ResourceView
    from compute_ops.providers.vast.report_instance_source import (
        ReportInstance,
        ReportSource,
    )


def cost_fields(
    accepted: Decimal | None,
    instance: ReportInstance,
    now: float,
) -> dict[str, object]:
    """Return the accepted price and cost-so-far fields shown for one instance."""
    if accepted is None:
        return {}
    price_per_hour = float(accepted)
    started = instance.started_at
    if started is None:
        return {"price_per_hour": price_per_hour}
    return {
        "price_per_hour": price_per_hour,
        "cost_estimate": describe_cost(
            accepted,
            elapsed_hours(started, now),
            inet_down_cost=instance.inbound_cost,
            inet_up_cost=instance.outbound_cost,
        ),
    }


def money(price_per_hour: object) -> str:
    """Return an hourly price as display text, or a dash where unknown."""
    if isinstance(price_per_hour, bool) or not isinstance(price_per_hour, int | float):
        return "-"
    return f"${price_per_hour:.3f}/h"


def entry_of(view: ResourceView) -> dict[str, object]:
    """Return one resource as the identifying fields a listing shows."""
    return {
        "kind": view.kind.value,
        "label": view.label,
        "machine_id": view.machine_id,
        "vast_id": view.ref.native_id,
    }


def live_costings(
    source: ReportSource,
    views: Sequence[ResourceView],
    now: float,
) -> list[dict[str, object]]:
    """Return every live resource with its machine and, where known, its cost.

    Only a recorded instance with accepted terms is priced; anything else
    shows no price at all. An instance the account no longer lists shows none
    either, but one that could not be read at all raises instead.
    """
    entries: list[dict[str, object]] = []
    for view in views:
        entry = entry_of(view)
        entries.append(entry)
        if view.kind is not ResourceKind.INSTANCE:
            continue
        instance, _ = observe_instance(source, view.ref, tolerate=False)
        if instance is None:
            continue
        entry.update(cost_fields(view.rate, instance, now))
    return entries
