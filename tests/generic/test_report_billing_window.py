#!/usr/bin/env python3
# Check that records are attributed to the half-open window without proration.
"""A straddler downgrades coverage; a wholly outside record is simply not counted."""

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING

from report_billing_ledgers import INSTANCE, WINDOW, Ledgers, charge, with_ledger
from report_billing_support import explicit, listing, states
from report_inventory_rows import batch
from report_inventory_support import Script
from resource_fixtures import adopted
from state_support import ACCOUNT

from compute_ops.providers.base.provider_ledger import ChargeLedger, LedgerCoverage

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound


def test_a_straddling_record_downgrades_an_available_ledger_to_partial(
    installed_bound: Bound,
) -> None:
    kept = adopted(installed_bound, "0021", INSTANCE)
    ref = kept.target.identity
    inside = charge(ref)
    across = replace(charge(ref, record="r9"), start=WINDOW.start - timedelta(hours=1))
    across = replace(across, end=WINDOW.start + timedelta(hours=1))
    ledger = ChargeLedger(charges=(inside, across), coverage=LedgerCoverage.AVAILABLE)
    reader = Ledgers(answers={(ref, INSTANCE): ledger})
    script = Script("vast", ACCOUNT, batch(listing(kept)))
    report = explicit(installed_bound.root, with_ledger(script, reader))
    assert states(report) == [("vast", "0021", "partial")]
    (row,) = report.resources
    assert row.charges is not None
    assert [r.charge for r in row.charges.records] == [inside]
    assert report.status_exit == 3


def test_a_record_wholly_outside_the_window_is_not_a_fault(
    installed_bound: Bound,
) -> None:
    kept = adopted(installed_bound, "0021", INSTANCE)
    ref = kept.target.identity
    old = charge(ref, record="old", ends=WINDOW.start - timedelta(days=2))
    ledger = ChargeLedger(charges=(old,), coverage=LedgerCoverage.AVAILABLE)
    reader = Ledgers(answers={(ref, INSTANCE): ledger})
    script = Script("vast", ACCOUNT, batch(listing(kept)))
    report = explicit(installed_bound.root, with_ledger(script, reader))
    assert states(report) == [("vast", "0021", "available")]
    (row,) = report.resources
    assert row.charges is not None
    assert row.charges.records == ()
    assert report.status_exit == 0
