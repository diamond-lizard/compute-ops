"""List live resources, their costs and how to reach recorded instances."""

from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_text
from compute_ops.core.restored_pin import restored_pin
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.vast.cost_report import cost_fields
from compute_ops.providers.vast.endpoint_check import judge_endpoint
from compute_ops.providers.vast.fresh_account import AccountCheck
from compute_ops.providers.vast.reconcile_sources import INSTANCE
from compute_ops.providers.vast.restored_status import read_instance, restored_fields
from compute_ops.providers.vast.retrieval import instance_commands

if TYPE_CHECKING:
    from compute_ops.core.config_schema import GenericConfig
    from compute_ops.core.reconcile_types import Reconciliation, ResourceView
    from compute_ops.core.usable_known_hosts import PinLookup
    from compute_ops.providers.vast.checked_connection import AccountVerifier
    from compute_ops.providers.vast.vast_client import VastClient

GONE = "vast.ai no longer lists this instance"
UNASKED = "vast.ai could not be asked about this instance"


def status_rows(  # noqa: PLR0913
    client: VastClient,
    full: GenericConfig,
    report: Reconciliation,
    pins: PinLookup,
    now: float,
    *,
    verify: AccountVerifier | None = None,
) -> list[dict[str, object]]:
    """Return one row per live resource; instances say what they cost so far.

    Nothing here writes or takes the writer lock: the report came from a
    guarded read, and the connection data is read under a shared grant.
    ``verify`` is the checked connection's account verifier. It is called with
    ``client`` at most once for the whole listing, and only if a restored pin
    needs it; without it such an endpoint is reported unverified.

    Only ``report.live`` is listed. Recorded instances the account no longer
    lists are in ``report.vanished``, which neither this listing nor its
    renderer shows, so a restored pin whose instance vanished gets no saved
    command here; showing one needs that report contract to change.
    """
    account = AccountCheck(client, verify)
    rows: list[dict[str, object]] = []
    for view in report.live:
        row: dict[str, object] = {"label": view.label, "machine_id": view.machine_id}
        if view.kind == INSTANCE and view.vast_id is not None:
            row.update(instance_status(client, full, pins, view, now, account=account))
        rows.append(row)
    return rows


def instance_status(  # noqa: PLR0913
    client: VastClient,
    full: GenericConfig,
    pins: PinLookup,
    view: ResourceView,
    now: float,
    *,
    account: AccountCheck | None = None,
) -> dict[str, object]:
    """Return cost and reach information from a single instance read.

    The price is the accepted one on record, if any; a manual or unrecorded
    instance has none and shows none. A pin carried forward by a restore shows
    its saved commands whatever the provider says --- or fails to say --- and
    states whether the provider's endpoint was confirmed, changed or unverified
    at this moment. A failed lookup is raised unless such a pin is at stake.
    ``account`` is the run's shared proof; none means nothing is confirmed.
    """
    if view.vast_id is None:
        return {}
    identity = ResourceId(pins.proof.provider, native_text(view.vast_id))
    restored = restored_pin(pins, identity, full.ssh_private_key_path)
    record, failed = read_instance(client, view.vast_id, tolerate=restored is not None)
    row: dict[str, object] = {}
    if record is not None:
        row.update(cost_fields(view.rate, record, now))
    elif restored is None or not failed:
        row["note"] = GONE
    else:
        row["note"] = UNASKED
    if restored is not None:
        verdict = judge_endpoint(
            restored, record, lookup_failed=failed, local=pins.proof, account=account
        )
        row.update(restored_fields(restored, verdict))
    elif record is not None:
        row.update(instance_commands(full, pins, identity, record))
    return row
