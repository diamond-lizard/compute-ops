#!/usr/bin/env python3
# Check acceptance cases: mixed provider support, exact UTC spans and narrow coverage.
"""Real disposable state; supported failures and unsupported providers coexist."""

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest
from common_report_support import broken, seen
from repeated_hour import RepeatedHour
from report_billing_ledgers import INSTANCE, WINDOW, Ledgers, charge, with_ledger
from report_billing_support import adopt_second, explicit, listing, states
from report_inventory_rows import batch
from report_inventory_support import Script
from resource_fixtures import adopted
from state_support import ACCOUNT, SECOND

from compute_ops.core.reports.report_billing_types import BillingState, ChargeRequest
from compute_ops.providers.base.provider_ledger import (
    ChargeLedger,
    ChargeWindow,
    LedgerCoverage,
)

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

FIRST = datetime(2026, 11, 1, 1, 30, tzinfo=RepeatedHour())
LATER = FIRST.replace(fold=1)


def test_a_failing_supported_provider_and_an_unsupported_one_are_both_reported(
    installed_bound: Bound,
) -> None:
    kept = adopted(installed_bound, "0021", INSTANCE)
    other = adopt_second(installed_bound, "0031")
    fact = charge(kept.target.identity)
    reader = Ledgers(answers={(kept.target.identity, INSTANCE): broken()})
    vast = Script("vast", ACCOUNT, batch(listing(kept, fact)))
    found = seen("0031", other.target.label, provider="another")
    another = Script("another", SECOND, batch(found))
    report = explicit(
        installed_bound.root, with_ledger(vast, reader), with_ledger(another, None)
    )
    assert reader.natives() == ["0021"]
    assert states(report) == [
        ("another", None, "unsupported"),
        ("vast", "0021", "failed"),
    ]
    by_id = {r.ref.native_id: r for r in report.resources}
    assert by_id.keys() == {"0021", "0031"}
    held = by_id["0021"].charges
    assert held is not None
    assert [r.charge for r in held.records] == [fact]
    assert report.provider_errors == ()
    assert report.status_exit == 3


@pytest.mark.parametrize(
    ("now", "days", "start"),
    [
        (datetime(2026, 3, 2, tzinfo=UTC), 3, datetime(2026, 2, 27, tzinfo=UTC)),
        (datetime(2027, 1, 2, tzinfo=UTC), 5, datetime(2026, 12, 28, tzinfo=UTC)),
        (FIRST, 1, datetime(2026, 10, 31, 5, 30, tzinfo=UTC)),
        (LATER, 1, datetime(2026, 10, 31, 6, 30, tzinfo=UTC)),
    ],
)
def test_the_window_spans_exact_utc_days_across_rollovers_and_repeated_hours(
    now: datetime, days: int, start: datetime
) -> None:
    window = ChargeRequest(now=now, lookback_days=days).window
    assert window == ChargeWindow(start=start, end=now)
    assert window.end - window.start == timedelta(hours=24 * days)


def test_a_shorter_confirmed_interval_is_partial_with_its_exact_coverage(
    installed_bound: Bound,
) -> None:
    kept = adopted(installed_bound, "0021", INSTANCE)
    ref = kept.target.identity
    shorter = ChargeWindow(start=WINDOW.start + timedelta(days=2), end=WINDOW.end)
    inside = charge(ref)
    ledger = ChargeLedger(
        charges=(inside,), coverage=LedgerCoverage.AVAILABLE, covered=shorter
    )
    reader = Ledgers(answers={(ref, INSTANCE): ledger})
    script = Script("vast", ACCOUNT, batch(listing(kept), seen("0022", None)))
    report = explicit(installed_bound.root, with_ledger(script, reader))
    (entry,) = report.billing_coverage
    assert (entry.state, entry.covered) == (BillingState.PARTIAL, shorter)
    (row,) = report.resources
    assert row.charges is not None
    assert (row.charges.coverage, row.charges.partial) == (shorter, True)
    assert [r.charge for r in row.charges.records] == [inside]
    assert [(o.provider, o.count) for o in report.other_resources] == [("vast", 1)]
    assert report.provider_errors == ()
    assert report.status_exit == 3
