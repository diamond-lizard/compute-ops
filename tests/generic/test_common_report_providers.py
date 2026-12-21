#!/usr/bin/env python3
# Check provider grouping, coverage, unavailable scopes and exit precedence.
"""A failed or missing listing is a gap, never an empty account or a disappearance."""

from typing import TYPE_CHECKING

from common_report_support import OURS, TOOL, broken, report_of, seen
from report_inventory_rows import batch
from report_inventory_support import Script
from resource_fixtures import adopted
from state_support import ACCOUNT

from compute_ops.core.reports.inventory_results import Coverage, Reason, Unavailable
from compute_ops.core.reports.issues import IssueType
from compute_ops.core.reports.report_billing_types import BillingCoverage, BillingState
from compute_ops.core.reports.report_service import build_report
from compute_ops.core.reports.report_types import ProviderProblem
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

NETWORK = FailureCause.NETWORK


def test_a_partial_kind_and_a_failed_kind_are_each_identified(
    installed_bound: Bound,
) -> None:
    script = Script(
        "vast",
        ACCOUNT,
        batch(seen("1", None), complete=False),
        broken(),
    )
    report = report_of(installed_bound.root, script)
    assert report.provider_errors == (
        ProviderProblem("vast", ResourceKind.INSTANCE, Coverage.PARTIAL, None, None),
        ProviderProblem(
            "vast", ResourceKind.VOLUME, Coverage.FAILED, Reason.PROVIDER_ERROR, NETWORK
        ),
    )
    (other,) = report.other_resources
    assert (other.count, other.partial) == (1, True)
    assert (report.status_exit, report.reconcile_exit) == (3, 3)


def test_one_failed_provider_does_not_hide_or_zero_the_other(
    installed_bound: Bound,
) -> None:
    good = Script("vast", ACCOUNT, batch(seen("1", None), seen("2", OURS)))
    refused = Script("another", ProviderFailure(FailureCause.AUTH), batch())
    report = report_of(installed_bound.root, good, refused)
    assert [(o.provider, o.count) for o in report.other_resources] == [("vast", 1)]
    assert [r.ref.native_id for r in report.resources] == ["2"]
    assert report.provider_errors == (
        ProviderProblem(
            "another",
            None,
            Coverage.FAILED,
            Reason.ACCOUNT_UNVERIFIED,
            FailureCause.AUTH,
        ),
    )
    assert report.billing_coverage == (
        BillingCoverage("another", BillingState.UNAVAILABLE, None),
    )


def test_an_unsupported_kind_beside_a_complete_one_is_not_a_failure(
    installed_bound: Bound,
) -> None:
    script = Script("vast", ACCOUNT, batch(seen("1", None)))
    report = report_of(installed_bound.root, script)
    (other,) = report.other_resources
    assert (other.count, other.partial) == (1, False)
    assert (report.provider_errors, report.status_exit) == ((), 0)


def test_an_unavailable_scope_and_a_missing_scope_are_both_unavailable(
    installed_bound: Bound,
) -> None:
    adopted(installed_bound, "0021", ResourceKind.INSTANCE)
    failure = ProviderFailure(FailureCause.OWNER_PROOF_UNAVAILABLE)
    scopes = (Unavailable("another", failure),)
    report = build_report(installed_bound.root, scopes, TOOL)
    names = [(p.provider, p.kind, p.reason) for p in report.provider_errors]
    assert names == [
        ("another", None, Reason.UNAVAILABLE),
        ("vast", None, Reason.UNAVAILABLE),
    ]
    assert report.other_resources == ()
    assert IssueType.UNEXPECTED_DISAPPEARANCE not in [i.type for i in report.issues]
    assert report.status_exit == 3
