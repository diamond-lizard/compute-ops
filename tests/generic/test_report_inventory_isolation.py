#!/usr/bin/env python3
# Check that one provider's or kind's failure never revokes another's evidence.
"""Verified rows survive incompleteness; errors stay scoped and sanitized."""

from typing import TYPE_CHECKING

import pytest
from report_inventory_rows import batch, inst, vol
from report_inventory_support import Script
from state_support import ACCOUNT, SECOND

from compute_ops.core.reports.inventory_results import (
    Coverage,
    Fault,
    Reason,
    Unavailable,
)
from compute_ops.core.reports.inventory_service import collect_inventory
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_outcomes import ProviderCallError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound


def test_a_provider_error_is_scoped_and_sanitized(installed_bound: Bound) -> None:
    error = ProviderCallError(ProviderFailure(FailureCause.NETWORK), "key=token-123")
    broken = Script("vast", ACCOUNT, error, batch(vol("vast", "4")))
    fine = Script("another", SECOND, batch(inst("another", "5")))
    sources = (broken.source(), fine.source())
    vast, other = collect_inventory(installed_bound.root, sources).providers
    fault = Fault(Reason.PROVIDER_ERROR, FailureCause.NETWORK)
    assert (vast.instances.coverage, vast.instances.fault) == (Coverage.FAILED, fault)
    assert [row.ref.native_id for row in vast.volumes.rows] == ["4"]
    assert vast.volumes.coverage is Coverage.COMPLETE
    assert [row.ref.native_id for row in other.instances.rows] == ["5"]
    assert "token-123" not in repr((vast, other))


@pytest.mark.parametrize("instances_complete", [False, True])
def test_an_incomplete_kind_never_revokes_the_other(
    installed_bound: Bound, *, instances_complete: bool
) -> None:
    script = Script(
        "vast",
        ACCOUNT,
        batch(inst("vast", "1"), complete=instances_complete),
        batch(vol("vast", "2"), complete=not instances_complete),
    )
    (vast,) = collect_inventory(installed_bound.root, (script.source(),)).providers
    complete, partial = Coverage.COMPLETE, Coverage.PARTIAL
    expected = (complete, partial) if instances_complete else (partial, complete)
    assert (vast.instances.coverage, vast.volumes.coverage) == expected
    assert [row.ref.native_id for row in vast.instances.rows] == ["1"]
    assert [row.ref.native_id for row in vast.volumes.rows] == ["2"]


def test_an_unavailable_scope_does_not_stop_others(installed_bound: Bound) -> None:
    down = Unavailable("another", ProviderFailure(FailureCause.AUTH))
    fine = Script("vast", ACCOUNT, batch(inst("vast", "1")))
    scopes = (down, fine.source())
    other, vast = collect_inventory(installed_bound.root, scopes).providers
    fault = Fault(Reason.UNAVAILABLE, FailureCause.AUTH)
    assert (other.account, other.fault, other.instances.fault) == (None, fault, fault)
    assert other.instances.coverage is Coverage.FAILED
    assert [row.ref.native_id for row in vast.instances.rows] == ["1"]


def test_one_scope_per_provider(installed_bound: Bound) -> None:
    twice = (Script("vast", ACCOUNT).source(), Script("vast", ACCOUNT).source())
    with pytest.raises(ValueError, match="one inventory scope"):
        collect_inventory(installed_bound.root, twice)
