#!/usr/bin/env python3
# Check that a supported source's failure or partial coverage is disclosed, not hidden.
"""Positives and visible rows survive; any such gap is exit 3 apart from inventory."""

from typing import TYPE_CHECKING

import pytest
from common_report_support import broken
from report_billing_ledgers import INSTANCE, Ledgers, charge, with_ledger
from report_billing_support import explicit, listing, states
from report_inventory_rows import batch
from report_inventory_support import Script
from resource_fixtures import adopted
from state_support import ACCOUNT

from compute_ops.core.reports.report_billing_types import BillingState
from compute_ops.providers.base.provider_failures import FailureCause
from compute_ops.providers.base.provider_ledger import ChargeLedger, LedgerCoverage

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound


@pytest.mark.parametrize(
    ("coverage", "state"),
    [
        (LedgerCoverage.PARTIAL, BillingState.PARTIAL),
        (LedgerCoverage.UNAVAILABLE, BillingState.UNAVAILABLE),
    ],
)
def test_incomplete_ledger_coverage_keeps_positives_and_requires_exit_three(
    installed_bound: Bound, coverage: LedgerCoverage, state: BillingState
) -> None:
    kept = adopted(installed_bound, "0021", INSTANCE)
    ref = kept.target.identity
    ledger = ChargeLedger(charges=(charge(ref),), coverage=coverage, detail="raw text")
    reader = Ledgers(answers={(ref, INSTANCE): ledger})
    script = Script("vast", ACCOUNT, batch(listing(kept)))
    report = explicit(installed_bound.root, with_ledger(script, reader))
    (entry,) = report.billing_coverage
    assert entry.state is state
    (row,) = report.resources
    assert row.charges is not None
    assert row.charges.partial
    assert report.provider_errors == ()
    assert (report.status_exit, report.reconcile_exit) == (3, 0)


def test_a_failed_read_is_failed_not_unsupported_and_keeps_listing_charges(
    installed_bound: Bound,
) -> None:
    kept = adopted(installed_bound, "0021", INSTANCE)
    fine = adopted(installed_bound, "0022", INSTANCE)
    fact = charge(kept.target.identity)
    reader = Ledgers(answers={(kept.target.identity, INSTANCE): broken()})
    script = Script("vast", ACCOUNT, batch(listing(kept, fact), listing(fine)))
    report = explicit(installed_bound.root, with_ledger(script, reader))
    assert states(report) == [
        ("vast", "0021", "failed"),
        ("vast", "0022", "available"),
    ]
    (failed,) = (e for e in report.billing_coverage if e.state is BillingState.FAILED)
    assert failed.cause is FailureCause.NETWORK
    by_id = {r.ref.native_id: r for r in report.resources}
    held = by_id["0021"].charges
    assert held is not None
    assert [r.charge for r in held.records] == [fact]
    assert len(report.resources) == 2
    assert report.provider_errors == ()
    assert report.status_exit == 3
