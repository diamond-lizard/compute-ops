#!/usr/bin/env python3
# Check a record listed under an altered or missing label stays a resource.
"""It keeps its accepted terms, gets no connection data and is not an other row."""

from typing import TYPE_CHECKING

import pytest
from common_report_support import THEIRS, Offers, report_of, seen
from rental_fixtures import running
from report_inventory_rows import batch
from report_inventory_support import Script
from state_support import ACCOUNT

from compute_ops.core.reports.report_links import ConnectionSetup

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound


@pytest.mark.parametrize("label", [THEIRS, None], ids=["altered", "unlabelled"])
def test_a_relabelled_record_stays_a_resource_with_terms_and_no_connection(
    installed_bound: Bound, tmp_path: Path, label: str | None
) -> None:
    offers = Offers()
    setup = ConnectionSetup(tmp_path / "key", lambda _: (), offers)
    listed = batch(seen("9", label, endpoint=True))
    script = Script("vast", ACCOUNT, listed, batch())
    with running(installed_bound) as run:
        kept = run.confirm("9")
        root = installed_bound.root
        report = report_of(root, script, show_all=True, connections=setup)
        accepted = run.attempt.quote
    (row,) = report.resources
    assert (row.owned, row.recorded, row.resource) == (False, True, kept)
    assert row.terms == accepted
    assert (row.connection, offers.refs) == (None, [])
    (other,) = report.other_resources
    assert (other.count, other.rows, report.issues) == (0, (), ())
