"""Comparing vast.ai's account against the local state, in both directions.

The local state is never the final word on what exists; the account is. This
check is what makes that principle usable: available at any time, it says what
the account has that nothing records, what the records claim that the account
no longer has, which of this project's own attempts it cannot vouch for, which
pin files have no instance behind them, and what work stalled or is running.

It only reads. The provider is listed between two guarded captures of the
local state, which must agree, so a report that comes back is consistent.
Nothing here adopts, creates, destroys or prunes anything.
"""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core import reconcile_work as work
from compute_ops.core.reconcile_keys import orphaned
from compute_ops.core.reconcile_recorded import recorded_views, require_bound
from compute_ops.core.reconcile_types import Reconciliation, ResourceView
from compute_ops.core.state.bindings import require_proof
from compute_ops.core.state.operation_probe import Liveness
from compute_ops.core.state.snapshot_bracket import bracket
from compute_ops.providers.vast.reconcile_sources import live_resources

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.core.state.snapshots import ReportEvidence
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.vast.vast_client import VastClient

type Key = tuple[str, int | None]


def reconcile(client: VastClient, access: StateAccess) -> Reconciliation:
    """Return everywhere the account and the selected root's records disagree."""
    proof = require_proof(access.verify())

    def inventory(seen: ReportEvidence) -> Reconciliation:
        """Compare inside the bracket, with the provider listed in between."""
        require_bound(seen, proof)
        recorded = recorded_views(access.root, seen, proof.provider)
        live = live_resources(client, access.tool.label_prefix)
        return compare(proof.provider, seen, live, recorded)

    return bracket(access.root, inventory)[1]


def _key(view: ResourceView) -> Key:
    """Return what identifies a resource within one provider: kind and number."""
    return view.kind, view.vast_id


def compare(
    provider: str,
    seen: ReportEvidence,
    live: Sequence[ResourceView],
    recorded: Sequence[ResourceView],
) -> Reconciliation:
    """Join the two sides by kind and native ID, never by label or by number alone."""
    claimed = {_key(view): view for view in recorded}
    present = {_key(view) for view in live}
    ops = seen.operations
    busy = any(item.liveness is Liveness.ACTIVE for item in ops)
    return Reconciliation(
        unattributable=tuple(
            v
            for v in live
            if _key(v) not in claimed and not work.creating(ops, provider, v)
        ),
        vanished=tuple(
            v
            for v in recorded
            if _key(v) not in present and not work.deleting(ops, provider, v)
        ),
        unclear_attempts=work.unsettled(ops),
        orphaned_host_keys=orphaned(seen.inventory, busy=busy),
        live=tuple(
            replace(v, rate=claimed[_key(v)].rate) if _key(v) in claimed else v
            for v in live
        ),
        interrupted=work.interrupted_work(ops),
        active=work.active_work(ops),
    )
