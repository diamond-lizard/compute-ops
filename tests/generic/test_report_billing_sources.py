#!/usr/bin/env python3
# Check what an explicit charge request reports for each kind of ledger source.
"""Supported, unsupported and unavailable sources are never confused with empty."""

from typing import TYPE_CHECKING

from report_billing_ledgers import INSTANCE, WINDOW, Ledgers, charge, with_ledger
from report_billing_support import explicit, listing, states
from report_inventory_rows import batch
from report_inventory_support import Script
from resource_fixtures import adopted
from state_support import ACCOUNT

from compute_ops.core.reports.inventory_results import Reason, Unavailable
from compute_ops.core.reports.report_billing_types import BillingState
from compute_ops.core.reports.report_charge_types import ChargeSource
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_ledger import ChargeLedger, LedgerCoverage

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound


def test_a_confirmed_empty_ledger_is_available_with_no_observed_amounts(
    installed_bound: Bound,
) -> None:
    kept = adopted(installed_bound, "0021", INSTANCE)
    script = Script("vast", ACCOUNT, batch(listing(kept)))
    report = explicit(installed_bound.root, with_ledger(script, Ledgers()))
    (row,) = report.resources
    assert row.charges is not None
    assert (row.charges.records, row.charges.partial) == ((), False)
    assert row.charges.coverage == WINDOW
    (entry,) = report.billing_coverage
    assert (entry.state, entry.covered) == (BillingState.AVAILABLE, WINDOW)
    assert report.status_exit == 0


def test_an_identical_record_from_listing_and_ledger_is_counted_once(
    installed_bound: Bound,
) -> None:
    kept = adopted(installed_bound, "0021", INSTANCE)
    ref = kept.target.identity
    same = charge(ref)
    extra = charge(ref, amount="2.00", record="r2", ends=same.start)
    ledger = ChargeLedger(charges=(same, extra), coverage=LedgerCoverage.AVAILABLE)
    reader = Ledgers(answers={(ref, INSTANCE): ledger})
    script = Script("vast", ACCOUNT, batch(listing(kept, same)))
    report = explicit(installed_bound.root, with_ledger(script, reader))
    (row,) = report.resources
    assert row.charges is not None
    assert sorted(r.charge.provider_record_id or "" for r in row.charges.records) == [
        "r1",
        "r2",
    ]
    assert ChargeSource.LEDGER in {r.source for r in row.charges.records}
    assert states(report) == [("vast", "0021", "available")]


def test_a_provider_without_a_ledger_is_unsupported_and_keeps_listing_charges(
    installed_bound: Bound,
) -> None:
    kept = adopted(installed_bound, "0021", INSTANCE)
    fact = charge(kept.target.identity)
    script = Script("vast", ACCOUNT, batch(listing(kept, fact)))
    report = explicit(installed_bound.root, with_ledger(script, None))
    (entry,) = report.billing_coverage
    assert (entry.state, entry.eligible) == (BillingState.UNSUPPORTED, 1)
    (row,) = report.resources
    assert row.charges is not None
    assert [r.charge for r in row.charges.records] == [fact]
    assert report.status_exit == 0


def test_a_composition_fault_is_unavailable_never_unsupported(
    installed_bound: Bound,
) -> None:
    adopted(installed_bound, "0021", INSTANCE)
    failure = ProviderFailure(FailureCause.OWNER_PROOF_UNAVAILABLE)
    report = explicit(installed_bound.root, Unavailable("vast", failure))
    assert states(report) == [("vast", None, "unavailable")]
    assert [p.reason for p in report.provider_errors] == [Reason.UNAVAILABLE]
    assert report.status_exit == 3
