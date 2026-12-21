#!/usr/bin/env python3
# Check row vetting and qualified identity across kinds and providers.
"""A native ID alone names nothing; bad rows are never published for their kind."""

from typing import TYPE_CHECKING

import pytest
from report_inventory_rows import batch, inst, vol
from report_inventory_support import Script
from state_support import ACCOUNT, SECOND

from compute_ops.core.reports.inventory_results import Coverage, Fault, Reason
from compute_ops.core.reports.inventory_service import collect_inventory

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

    from compute_ops.core.reports.inventory_types import InventoryBatch
    from compute_ops.providers.base.provider_inventory import InstanceInfo


@pytest.mark.parametrize(
    "bad",
    [
        batch(inst("vast", "1"), inst("vast", "1")),
        batch(inst("vast", "1"), inst("another", "2"), complete=False),
    ],
)
def test_duplicate_or_foreign_rows_reject_only_their_kind(
    installed_bound: Bound, bad: InventoryBatch[InstanceInfo]
) -> None:
    script = Script("vast", ACCOUNT, bad, batch(vol("vast", "1")))
    (vast,) = collect_inventory(installed_bound.root, (script.source(),)).providers
    assert vast.instances.coverage is Coverage.FAILED
    assert vast.instances.rows == ()
    assert vast.instances.fault == Fault(Reason.INVALID_ROWS)
    assert [row.ref.native_id for row in vast.volumes.rows] == ["1"]
    assert vast.volumes.coverage is Coverage.COMPLETE


def test_equal_native_ids_stay_distinct_across_kinds_and_providers(
    installed_bound: Bound,
) -> None:
    one = Script("vast", ACCOUNT, batch(inst("vast", "7")), batch(vol("vast", "7")))
    other = Script(
        "another", SECOND, batch(inst("another", "7")), batch(vol("another", "7"))
    )
    sources = (one.source(), other.source())
    found = collect_inventory(installed_bound.root, sources)
    refs = {
        (kind, row.ref)
        for item in found.providers
        for kind, rows in (
            ("instance", item.instances.rows),
            ("volume", item.volumes.rows),
        )
        for row in rows
    }
    assert len(refs) == 4
    assert all(item.instances.coverage is Coverage.COMPLETE for item in found.providers)
    assert all(item.volumes.coverage is Coverage.COMPLETE for item in found.providers)
