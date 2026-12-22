#!/usr/bin/env python3
# Check that a session report reads billed charges only when asked to.
"""The ledger is the provider adapter's; only its wire answers are scripted."""

import json
from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from destroy_answers import UNLISTED
from fake_transport import ok, refused
from library_api_support import session_at
from resource_fixtures import adopted
from vast_report_support import page

from compute_ops import ResourceId, ResourceKind
from compute_ops.core.reports.report_billing_types import BillingState
from compute_ops.providers.vast.vast_charge_pages import CHARGES_PATH
from compute_ops.reports import ChargeRequest, build_report

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site
    from fake_transport import Answer

NOW = datetime(2026, 1, 2, tzinfo=UTC)
DURING = int(datetime(2026, 1, 1, 6, tzinfo=UTC).timestamp())
CHARGE = {
    "source": "instance-21",
    "type": "instance",
    "currency": "USD",
    "amount": 2,
    "start": DURING,
    "end": DURING,
}
BILLED = ok(json.dumps({"results": [CHARGE], "total": 1, "next_token": None}))
DENIED = refused(403, "forbidden", "read denied")


def listing(place: Site) -> Answer:
    kept = adopted(place.bound, "21", ResourceKind.INSTANCE)
    row: dict[str, object] = {
        "id": 21,
        "actual_status": "running",
        "label": kept.target.label,
    }
    return ok(page([row], 1))


def test_an_ordinary_report_reads_no_charges(installed_site: Site) -> None:
    session, wire = session_at(installed_site, listing(installed_site), UNLISTED)
    build_report(session)
    assert not any(CHARGES_PATH in request.url for request in wire.requests)


@pytest.mark.parametrize(
    ("answer", "state", "amounts"),
    [
        (BILLED, BillingState.PARTIAL, [Decimal(2)]),
        (DENIED, BillingState.FAILED, []),
    ],
    ids=["billed", "denied"],
)
def test_requested_charges_are_never_presented_as_complete(
    installed_site: Site,
    answer: Answer,
    state: BillingState,
    amounts: list[Decimal],
) -> None:
    session, _ = session_at(installed_site, listing(installed_site), UNLISTED, answer)
    report = build_report(session, charges=ChargeRequest(now=NOW, lookback_days=1))
    ref = ResourceId("vast", "21")
    (entry,) = [item for item in report.billing_coverage if item.ref == ref]
    assert entry.state is state
    (row,) = [item for item in report.resources if item.ref == ref]
    held = () if row.charges is None else row.charges.records
    assert [item.charge.amount for item in held] == amounts
