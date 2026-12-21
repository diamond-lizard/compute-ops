#!/usr/bin/env python3
# Check the exit code a complete reconciliation earns from its findings.
"""Active work alone exits 0; interrupted work or any other issue exits 4."""

import pytest

from compute_ops.core.reconcile_types import (
    Reconciliation,
    ResourceView,
    exit_status,
    is_settled,
)
from compute_ops.core.reconcile_work_types import OperationView, OrphanedKey
from compute_ops.providers.base.identity import ResourceId, ResourceKind

WORK = OperationView("op-7", "instance_create", "vast", ("a-1",), ("vast:9",))
VIEW = ResourceView(ResourceKind.INSTANCE, "compute_ops_x", ResourceId("vast", "9"), 6)
RUNNING = (WORK,)


def test_a_clean_report_with_running_work_and_live_resources_exits_zero() -> None:
    report = Reconciliation(live=(VIEW,), active=RUNNING)
    assert is_settled(report)
    assert exit_status(report) == 0


@pytest.mark.parametrize(
    "report",
    [
        Reconciliation(unattributable=(VIEW,), active=RUNNING),
        Reconciliation(vanished=(VIEW,), active=RUNNING),
        Reconciliation(orphaned_host_keys=(OrphanedKey("01", None),), active=RUNNING),
        Reconciliation(interrupted=RUNNING, active=RUNNING),
    ],
)
def test_any_issue_exits_four_even_beside_running_work(
    report: Reconciliation,
) -> None:
    assert not is_settled(report)
    assert exit_status(report) == 4
