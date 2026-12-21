#!/usr/bin/env python3
# Check accepted terms against current prices and state changes during outside reads.
"""Terms are the original agreement; a changed frame refuses the whole report."""

from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from common_report_support import Offers, report_of, seen
from rental_fixtures import running
from report_inventory_rows import batch
from report_inventory_support import Script
from resource_fixtures import adopted
from state_support import ACCOUNT

from compute_ops.core.reports.report_links import ConnectionSetup
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_rates import BandwidthRates, PublishedRate

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound


def test_accepted_terms_stay_apart_from_current_prices(installed_bound: Bound) -> None:
    with running(installed_bound) as run:
        item = run.confirm("9")
        current = PublishedRate(amount=Decimal(99), currency="USD", unit="GB")
        listed = replace(
            seen("9", item.target.label), bandwidth=BandwidthRates(inbound=current)
        )
        report = report_of(installed_bound.root, Script("vast", ACCOUNT, batch(listed)))
        accepted = run.attempt.quote
    (row,) = report.resources
    assert row.terms == accepted
    assert row.observation == listed


def test_a_manual_record_has_no_terms_not_zero_terms(installed_bound: Bound) -> None:
    kept = adopted(installed_bound, "0021", ResourceKind.INSTANCE)
    script = Script("vast", ACCOUNT, batch(seen("0021", kept.target.label)))
    (row,) = report_of(installed_bound.root, script).resources
    assert (row.recorded, row.terms) == (True, None)


def test_a_change_during_outside_reads_refuses_the_report(
    installed_bound: Bound, tmp_path: Path
) -> None:
    kept = adopted(installed_bound, "0021", ResourceKind.INSTANCE)
    script = Script(
        "vast", ACCOUNT, batch(seen("0021", kept.target.label, endpoint=True))
    )
    offers = Offers(
        during=lambda: adopted(installed_bound, "0022", ResourceKind.VOLUME)
    )
    setup = ConnectionSetup(tmp_path / "key", lambda _: (), offers)
    with pytest.raises(StateError):
        report_of(installed_bound.root, script, connections=setup)
    assert offers.refs == ["0021"]
