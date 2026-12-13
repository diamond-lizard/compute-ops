"""What destroying one instance means, assembled from records and account.

The confirmation before destroying must say what the thing is, how long
it has been costing money, what that comes to, and whether a run was
launched on it that nothing knows to have finished --- every part of
that taken from evidence, and left out honestly where the evidence is
missing: an instance no workflow claims has no accepted price to charge
against, and saying nothing about a number is not guessing at one.

What vast.ai itself has billed for bandwidth is fetched, never estimated.
"""

from collections.abc import Sequence
from pathlib import Path

from vast_engine.cost_report import started_at
from vast_engine.costs import describe_cost, elapsed_hours
from vast_engine.destroy_preview import UNCLAIMED, DestructionPreview, unfinished_runs
from vast_engine.instance_states import InstanceAbsentError
from vast_engine.reconcile_sources import claiming
from vast_engine.vast_charges import BandwidthCharges, bandwidth_charges
from vast_engine.vast_client import VastClient
from vast_engine.vast_instances import get_instance
from vast_engine.vast_payloads import Record, optional_number

HOST_KEY_NOTE = "destroying is irreversible; the host key record goes too"


def instance_preview_for(
    client: VastClient,
    areas: Sequence[Path],
    instance_vast_id: int,
    now: float,
) -> DestructionPreview:
    """Return what destroying one instance means, priced where possible.

    An identifier the account does not list is refused here outright,
    before anything is shown or asked.
    """
    claimed = claiming(areas, instance_vast_id)
    if claimed is None:
        price = None
        label = UNCLAIMED
        runs: tuple[str, ...] = ()
    else:
        price = claimed[1].price_per_hour
        label = claimed[1].label
        runs = unfinished_runs(claimed[0], instance_vast_id)
    record = get_instance(client, instance_vast_id)
    if record is None:
        raise InstanceAbsentError(
            instance_vast_id,
            "; there is nothing to destroy. If reconciliation reports a "
            f"stale record for it, 'speakjump-ops forget "
            f"{instance_vast_id}' discards it",
        )
    started = started_at(record)
    bandwidth = (
        None
        if started is None
        else bandwidth_charges(client, instance_vast_id, int(started), int(now))
    )
    detail = _detail(record, price, now, bandwidth)
    return DestructionPreview(
        what=f"instance {instance_vast_id}",
        label=label,
        detail=detail,
        runs_in_progress=runs,
    )


def _detail(
    record: Record,
    price: float | None,
    now: float,
    bandwidth: BandwidthCharges | None,
) -> str:
    """Return the cost line for one instance, plus the host-key note."""
    started = started_at(record)
    if price is None:
        cost = (
            "its accepted price is not recorded here, so its accrued "
            "cost cannot be estimated"
        )
    elif started is None:
        cost = (
            f"accepted at ${price:.3f}/hour; vast.ai reports no start "
            "time, so what has accrued cannot be estimated"
        )
    else:
        cost = describe_cost(
            price,
            elapsed_hours(started, now),
            inet_down_cost=optional_number(record, "inet_down_cost"),
            inet_up_cost=optional_number(record, "inet_up_cost"),
        )
    bill = (
        ""
        if bandwidth is None
        else (
            f"; vast.ai has billed ${bandwidth.down_dollars:.2f} downloading "
            f"and ${bandwidth.up_dollars:.2f} uploading so far"
        )
    )
    return f"{cost}{bill}; {HOST_KEY_NOTE}"
