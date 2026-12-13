"""Comparing vast.ai's account against the local records, in both directions.

The local record is never the final word on what exists; the account is. This
check is what makes that principle usable: available at any time, it says what
the account has that no record accounts for, what the records claim that the
account no longer has, which of this project's own attempts it cannot vouch for,
and which recorded host keys belong to instances that are gone.

It only reads. Nothing here adopts, creates or destroys anything, and nothing is
written to either workflow's records, so running it can never disturb the
bookkeeping it is examining.

Runs are deliberately absent: a run is local bookkeeping with no counterpart on
vast.ai, so there is nothing about it for two sides to disagree over.
"""

from collections.abc import Sequence
from pathlib import Path

from vast_engine.reconcile_sources import live_resources, recorded_resources
from vast_engine.reconcile_types import Reconciliation, ResourceView
from vast_engine.record_store import list_records
from vast_engine.state_records import AttemptRecord, AttemptStatus, HostKeyRecord
from vast_engine.vast_client import VastClient

SETTLED_STATUSES = frozenset(
    {AttemptStatus.CONFIRMED.value, AttemptStatus.ABANDONED.value},
)


def reconcile(client: VastClient, state_dirs: Sequence[Path]) -> Reconciliation:
    """Return everywhere the account and both workflows' records disagree."""
    live = live_resources(client)
    recorded = recorded_resources(state_dirs)
    return Reconciliation(
        unattributable=tuple(missing_from(live, labels_of(recorded))),
        vanished=tuple(missing_from(recorded, labels_of(live))),
        unclear_attempts=tuple(unsettled_attempts(state_dirs)),
        orphaned_host_keys=tuple(orphaned_host_keys(state_dirs, live)),
        live=tuple(live),
    )


def labels_of(views: Sequence[ResourceView]) -> set[str]:
    """Return the labels one side of the comparison knows about."""
    return {view.label for view in views}


def missing_from(views: Sequence[ResourceView], known: set[str]) -> list[ResourceView]:
    """Return the resources whose label the other side never mentions."""
    return [view for view in views if view.label not in known]


def unsettled_attempts(state_dirs: Sequence[Path]) -> list[AttemptRecord]:
    """Return the creation attempts this project cannot vouch for either way."""
    found: list[AttemptRecord] = []
    for state_dir in state_dirs:
        attempts = list_records(state_dir, AttemptRecord)
        found.extend(a for a in attempts if a.status not in SETTLED_STATUSES)
    return found


def orphaned_host_keys(
    state_dirs: Sequence[Path],
    live: Sequence[ResourceView],
) -> list[HostKeyRecord]:
    """Return recorded host keys whose instance is no longer on the account."""
    live_ids = {view.vast_id for view in live}
    found: list[HostKeyRecord] = []
    for state_dir in state_dirs:
        keys = list_records(state_dir, HostKeyRecord)
        found.extend(key for key in keys if key.instance_vast_id not in live_ids)
    return found
