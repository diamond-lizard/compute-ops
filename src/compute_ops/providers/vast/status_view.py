"""List live resources, their costs and how to reach recorded instances."""

from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_text
from compute_ops.core.restored_pin import restored_pin
from compute_ops.core.usable_known_hosts import usable_known_hosts
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.ssh_target import SshTarget
from compute_ops.providers.vast.cost_report import cost_fields
from compute_ops.providers.vast.endpoint_check import judge_instance
from compute_ops.providers.vast.reconcile_sources import INSTANCE
from compute_ops.providers.vast.restored_status import observe_instance, restored_fields
from compute_ops.providers.vast.retrieval import commands_for_target

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.reconcile_types import Reconciliation, ResourceView
    from compute_ops.core.usable_known_hosts import PinLookup
    from compute_ops.providers.vast.report_instance_source import (
        ReportInstance,
        ReportRun,
    )

GONE = "vast.ai no longer lists this instance"
UNASKED = "vast.ai could not be asked about this instance"


def status_rows(
    run: ReportRun,
    key_path: Path,
    report: Reconciliation,
    pins: PinLookup,
    now: float,
) -> list[dict[str, object]]:
    """Return one row per live resource; instances say what they cost so far.

    Nothing here writes or takes the writer lock. ``run.account`` is the shared
    proof, asked at most once and only if a restored pin needs it; without it
    such an endpoint is unverified. Only ``report.live`` is listed, so a restored
    pin whose instance is in ``report.vanished`` gets no saved command here.
    """
    rows: list[dict[str, object]] = []
    for view in report.live:
        row: dict[str, object] = {"label": view.label, "machine_id": view.machine_id}
        if view.kind == INSTANCE and view.vast_id is not None:
            row |= instance_status(run, key_path, pins, view, now)
        rows.append(row)
    return rows


def _reach(
    key_path: Path, pins: PinLookup, identity: ResourceId, instance: ReportInstance
) -> dict[str, str | None]:
    """Return the commands for an exact reported endpoint, or none without one."""
    if instance.endpoint is None:
        return {"reach": None}
    target = SshTarget(identity, *instance.endpoint, key_path)
    return commands_for_target(target, usable_known_hosts(pins, target))


def instance_status(
    run: ReportRun,
    key_path: Path,
    pins: PinLookup,
    view: ResourceView,
    now: float,
) -> dict[str, object]:
    """Return cost and reach information from a single instance read.

    The price is the accepted one on record, if any. A pin carried forward by a
    restore shows its saved commands whatever the provider says, with its endpoint
    check; an unreadable instance raises unless such a pin is at stake.
    """
    if view.vast_id is None:
        return {}
    identity = ResourceId(pins.proof.provider, native_text(view.vast_id))
    restored = restored_pin(pins, identity, key_path)
    instance, failed = observe_instance(
        run.source, identity, tolerate=restored is not None
    )
    row: dict[str, object] = {}
    if instance is not None:
        row |= cost_fields(view.rate, instance, now)
    else:
        row["note"] = UNASKED if failed else GONE
    if restored is not None:
        verdict = judge_instance(
            restored,
            instance,
            lookup_failed=failed,
            local=pins.proof,
            account=run.account,
        )
        row |= restored_fields(restored, verdict)
    elif instance is not None:
        row |= _reach(key_path, pins, identity, instance)
    return row
