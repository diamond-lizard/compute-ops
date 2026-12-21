#!/usr/bin/env python3
# Check the explicit charge request: exact window, eager refusal, no ordinary reads.
"""An invalid request is refused before any provider or local state is touched."""

from datetime import UTC, datetime, timedelta, timezone
from typing import TYPE_CHECKING, cast

import pytest
from common_report_support import TOOL, seen
from report_billing_ledgers import NOW, Ledgers, with_ledger
from report_inventory_rows import batch
from report_inventory_support import Script
from resource_fixtures import adopted
from state_support import ACCOUNT

from compute_ops.core.reports.report_billing_types import BillingState, ChargeRequest
from compute_ops.core.reports.report_service import build_report
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

NAIVE = datetime(2026, 12, 21, 12, 30)  # noqa: DTZ001
EARLIEST = datetime.min.replace(tzinfo=UTC)


def test_the_window_is_the_exact_consecutive_days_ending_at_the_report_time() -> None:
    local = datetime(2026, 12, 21, 20, 30, tzinfo=timezone(timedelta(hours=8)))
    request = ChargeRequest(now=local, lookback_days=3)
    assert request.window.end == NOW
    assert request.window.end.utcoffset() == timedelta(0)
    assert request.window.end - request.window.start == timedelta(hours=72)


@pytest.mark.parametrize(
    ("now", "days"),
    [
        (NOW, 0),
        (NOW, -1),
        (NOW, True),
        (NOW, 2.5),
        (NOW, "7"),
        (NOW, 10**10),
        (NAIVE, 7),
        (EARLIEST, 1),
    ],
    ids=["zero", "negative", "bool", "float", "text", "huge", "naive", "underflow"],
)
def test_an_invalid_request_is_refused_before_any_provider_is_called(
    installed_bound: Bound, now: datetime, days: object
) -> None:
    kept = adopted(installed_bound, "0021", ResourceKind.INSTANCE)
    script = Script("vast", ACCOUNT, batch(seen("0021", kept.target.label)))
    reader = Ledgers()
    source = with_ledger(script, reader)
    with pytest.raises(ValueError, match=r"lookback|timezone|range"):
        build_report(
            installed_bound.root,
            (source,),
            TOOL,
            charges=ChargeRequest(now=now, lookback_days=cast("int", days)),
        )
    assert script.calls == []
    assert reader.asked == []


def test_ordinary_status_asks_no_ledger_even_for_every_visible_row(
    installed_bound: Bound,
) -> None:
    kept = adopted(installed_bound, "0021", ResourceKind.INSTANCE)
    script = Script(
        "vast", ACCOUNT, batch(seen("0021", kept.target.label), seen("0022", None))
    )
    reader = Ledgers()
    source = with_ledger(script, reader)
    report = build_report(installed_bound.root, (source,), TOOL, show_all=True)
    assert reader.asked == []
    assert report.charge_window is None
    (entry,) = report.billing_coverage
    assert (entry.state, entry.eligible) == (BillingState.NOT_REQUESTED, 1)
    assert report.status_exit == 0
