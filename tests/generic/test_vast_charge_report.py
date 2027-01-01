#!/usr/bin/env python3
# Check that a Vast charge reaches both report formats over its whole days.
"""Rows are shaped as Vast sends them; only the wire answers are scripted."""

import json
from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest
from common_render_support import render
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from report_billing_ledgers import INSTANCE
from report_billing_support import explicit, listing, states
from report_inventory_rows import batch
from report_inventory_support import Script
from resource_fixtures import adopted
from state_support import ACCOUNT
from vast_ledger_fixtures import page

from compute_ops.providers.vast.charge_ledger import read_contract_charges

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound


# The requested window is 2026-12-14T12:30 to 2026-12-21T12:30.
COVERED = {
    "start": "2026-12-14T00:00:00+00:00",
    "end": "2026-12-22T00:00:00+00:00",
}


def _midnight(day: int) -> datetime:
    return datetime(2026, 12, day, tzinfo=UTC)


@pytest.mark.parametrize(
    ("first", "last", "extra", "money"),
    [
        (14, 16, {}, "$0.153"),
        (14, 14, {}, "$0.153"),
        (21, 21, {}, "$0.153"),
        (17, 18, {}, "$0.153"),
        (17, 17, {"currency": "EUR"}, "0.153 EUR"),
    ],
    ids=["first-day-and-later", "first-day-only", "today", "two-day", "stated"],
)
def test_a_vast_row_is_reported_over_its_days_in_both_formats(
    installed_bound: Bound,
    first: int,
    last: int,
    extra: dict[str, object],
    money: str,
) -> None:
    kept = adopted(installed_bound, "21", INSTANCE)
    row: dict[str, object] = {
        "source": "instance-21",
        "type": "instance",
        "description": "instance charges",
        "amount": 0.153,
        "start": int(_midnight(first).timestamp()),
        "end": int(_midnight(last).timestamp()),
        "metadata": {"label": kept.target.label},
        "items": [{"type": "gpu", "amount": 0.153}],
        **extra,
    }
    client = scripted_client(ScriptedTransport([ok(page(row, count=1))]))
    script = Script("vast", ACCOUNT, batch(listing(kept)))
    source = replace(
        script.source(),
        read_charges=lambda ref, kind, window: read_contract_charges(
            client, ref, kind, window=window
        ),
    )
    report = explicit(installed_bound.root, source)
    assert states(report) == [("vast", "21", "partial")]
    document = json.loads(render(report).text)
    assert document["charge_window"] == {
        "start": "2026-12-14T12:30:00+00:00",
        "end": "2026-12-21T12:30:00+00:00",
    }
    (found,) = document["resources"]
    (record,) = found["charges"]["records"]
    assert record["amount"] == "0.153"
    assert record["currency"] == extra.get("currency", "USD")
    assert record["from"] == _midnight(first).isoformat()
    assert record["to"] == _midnight(last + 1).isoformat()
    assert found["charges"]["coverage"] == COVERED
    assert document["billing_coverage"][0]["covered"] == COVERED
    text = render(report, as_json=False).text
    assert f"ledger contract: {money}, " in text
    assert "Requested window: 2026-12-14T12:30:00+00:00 to" in text
    shown = f"{COVERED['start']} to {COVERED['end']}"
    assert f"Covered interval: {shown} (UTC, end excluded)." in text
    assert "None shown yet" not in text
