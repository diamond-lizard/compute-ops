#!/usr/bin/env python3
# Check identity-first collection of provider listings against local evidence.
"""Listing happens only for a matching or unbound account, and never writes state."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from report_inventory_rows import batch, inst, vol
from report_inventory_support import Script
from report_support import tree_state
from resource_fixtures import adopted
from state_support import ACCOUNT, SECOND

from compute_ops.core.reports.inventory_results import Coverage, Fault, Reason
from compute_ops.core.reports.inventory_service import collect_inventory
from compute_ops.core.state.snapshots import observe
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.verified_account import VerifiedAccount

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound


def test_one_evidence_and_both_kinds(installed_bound: Bound) -> None:
    script = Script("vast", ACCOUNT, batch(inst("vast", "9")), batch(vol("vast", "9")))
    found = collect_inventory(installed_bound.root, (script.source(),))
    (vast,) = found.providers
    assert found.evidence == observe(installed_bound.root)
    assert (vast.account, vast.bound, vast.fault) == (ACCOUNT, True, None)
    assert vast.instances.coverage is vast.volumes.coverage is Coverage.COMPLETE
    assert script.calls == ["access", "instances", "volumes"]


def test_a_missing_volume_port_is_unsupported_not_incomplete(
    installed_bound: Bound,
) -> None:
    script = Script("vast", ACCOUNT, batch(inst("vast", "9")))
    (vast,) = collect_inventory(installed_bound.root, (script.source(),)).providers
    assert vast.volumes.coverage is Coverage.UNSUPPORTED
    assert (vast.volumes.rows, vast.volumes.fault) == ((), None)
    assert vast.instances.coverage is Coverage.COMPLETE
    assert script.calls == ["access", "instances"]


def test_an_unbound_provider_is_listed_without_any_write(
    installed_bound: Bound,
) -> None:
    root = installed_bound.root
    before, bindings = tree_state(root), observe(root).bindings
    script = Script("another", SECOND, batch(inst("another", "3")))
    (other,) = collect_inventory(root, (script.source(),)).providers
    assert (other.account, other.bound, other.fault) == (SECOND, False, None)
    assert [row.ref.native_id for row in other.instances.rows] == ["3"]
    assert (tree_state(root), observe(root).bindings) == (before, bindings)


def test_a_wrong_account_lists_nothing_for_a_provider_with_records(
    installed_bound: Bound,
) -> None:
    adopted(replace(installed_bound, account=SECOND), "0021", ResourceKind.INSTANCE)
    other = VerifiedAccount("another", "someone-else", 1)
    wrong = Script("another", other, batch(inst("another", "0021")), batch())
    right = Script("another", SECOND, batch(inst("another", "0021")))
    (refused,) = collect_inventory(installed_bound.root, (wrong.source(),)).providers
    (matched,) = collect_inventory(installed_bound.root, (right.source(),)).providers
    assert wrong.calls == ["access"]
    mismatch = Fault(Reason.ACCOUNT_MISMATCH)
    assert (refused.account, refused.bound, refused.fault) == (None, True, mismatch)
    assert refused.instances.coverage is refused.volumes.coverage is Coverage.FAILED
    assert (refused.instances.rows, refused.instances.fault) == ((), mismatch)
    assert matched.bound
    assert [row.ref.native_id for row in matched.instances.rows] == ["0021"]


@pytest.mark.parametrize(
    ("proof", "fault"),
    [
        (
            ProviderFailure(FailureCause.AUTH),
            Fault(Reason.ACCOUNT_UNVERIFIED, FailureCause.AUTH),
        ),
        (SECOND, Fault(Reason.WRONG_PROVIDER)),
    ],
)
def test_unverified_or_misnamed_proof_lists_nothing(
    installed_bound: Bound, proof: VerifiedAccount | ProviderFailure, fault: Fault
) -> None:
    script = Script("vast", proof, batch(inst("vast", "9")), batch())
    (vast,) = collect_inventory(installed_bound.root, (script.source(),)).providers
    assert script.calls == ["access"]
    assert (vast.account, vast.fault, vast.instances.rows) == (None, fault, ())
