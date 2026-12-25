#!/usr/bin/env python3
# Check a recorded resource keeps its costs and ledger under an altered label.
"""A record decides eligibility; a row without one is never read, any label."""

from typing import TYPE_CHECKING

import pytest
from common_render_support import decoded
from common_report_support import THEIRS, seen, volume
from report_billing_ledgers import INSTANCE, Ledgers, charge, with_ledger
from report_billing_support import explicit, states
from report_inventory_rows import batch
from report_inventory_support import Script
from resource_fixtures import adopted
from state_support import ACCOUNT

from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_ledger import ChargeLedger, LedgerCoverage

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

VOLUME = ResourceKind.VOLUME


@pytest.mark.parametrize("label", [THEIRS, None], ids=["altered", "unlabelled"])
def test_a_relabelled_record_is_read_and_a_foreign_row_is_not(
    installed_bound: Bound, label: str | None
) -> None:
    held = (
        adopted(installed_bound, "0021", INSTANCE),
        adopted(installed_bound, "0022", VOLUME),
    )
    answers = {}
    for item in held:
        ref, kind = item.target.identity, item.target.kind
        billed = (charge(ref, kind),)
        answers[ref, kind] = ChargeLedger(
            charges=billed, coverage=LedgerCoverage.AVAILABLE
        )
    reader = Ledgers(answers=dict(answers))
    script = Script(
        "vast",
        ACCOUNT,
        batch(seen("0021", label), seen("0023", THEIRS)),
        batch(volume("0022", label)),
    )
    report = explicit(installed_bound.root, with_ledger(script, reader), show_all=True)
    assert reader.natives() == ["0021", "0022"]
    assert states(report) == [
        ("vast", "0021", "available"),
        ("vast", "0022", "available"),
    ]
    document = decoded(report)
    for row in document["resources"]:
        assert row["current_rates"] is not None
        assert [r["amount"] for r in row["charges"]["records"]] == ["1.50"]
    (other,) = document["other_resources"]
    (unknown,) = other["rows"]
    assert (other["count"], unknown["id"]) == (1, "0023")
    facts = ("current_rates", "terms", "charges", "recorded_label")
    assert [unknown[name] for name in facts] == [None] * 4
