#!/usr/bin/env python3
# Check owned, recorded and foreign projection, and that --all stays separate.
"""A label decides ownership and an ID decides records; foreign rows get no data."""

from typing import TYPE_CHECKING

from common_report_support import OURS, THEIRS, Offers, report_of, seen, volume
from report_inventory_rows import batch
from report_inventory_support import Script
from resource_fixtures import adopted
from state_support import ACCOUNT

from compute_ops.core.reports.issues import IssueType
from compute_ops.core.reports.report_links import ConnectionSetup
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound


def test_all_expands_other_rows_and_never_changes_owned_ones(
    installed_bound: Bound,
) -> None:
    script = Script(
        "vast",
        ACCOUNT,
        batch(seen("1", OURS), seen("2", THEIRS), seen("3", None)),
        batch(volume("4", OURS), volume("5", THEIRS)),
    )
    plain = report_of(installed_bound.root, script)
    wide = report_of(installed_bound.root, script, show_all=True)
    assert wide.resources == plain.resources
    assert [r.ref.native_id for r in plain.resources] == ["1", "4"]
    (counted,) = plain.other_resources
    (expanded,) = wide.other_resources
    assert (counted.count, counted.rows, counted.partial) == (3, (), False)
    assert expanded.count == 3
    assert [r.ref.native_id for r in expanded.rows] == ["2", "3", "5"]
    assert not any(r.owned or r.recorded for r in expanded.rows)


def test_an_owned_row_without_a_record_stays_a_resource_and_an_issue(
    installed_bound: Bound,
) -> None:
    script = Script("vast", ACCOUNT, batch(seen("1", OURS)))
    report = report_of(installed_bound.root, script)
    (row,) = report.resources
    assert (row.owned, row.recorded, row.terms, row.connection) == (
        True,
        False,
        None,
        None,
    )
    assert [i.type for i in report.issues] == [IssueType.UNRECORDED_RESOURCE]


def test_a_relabelled_record_is_foreign_with_no_connection_or_terms(
    installed_bound: Bound, tmp_path: Path
) -> None:
    kept = adopted(installed_bound, "0021", ResourceKind.INSTANCE)
    script = Script(
        "vast", ACCOUNT, batch(seen("0021", THEIRS, endpoint=True)), batch()
    )
    offers = Offers()
    setup = ConnectionSetup(tmp_path / "key", lambda _: (), offers)
    report = report_of(installed_bound.root, script, show_all=True, connections=setup)
    assert report.resources == ()
    (other,) = report.other_resources
    (row,) = other.rows
    assert (row.owned, row.recorded, row.resource) == (False, True, kept)
    assert (row.terms, row.connection, offers.refs) == (None, None, [])


def test_only_owned_recorded_instances_with_endpoints_are_offered(
    installed_bound: Bound, tmp_path: Path
) -> None:
    ours = adopted(installed_bound, "0021", ResourceKind.INSTANCE)
    bare = adopted(installed_bound, "0022", ResourceKind.INSTANCE)
    disk = adopted(installed_bound, "0023", ResourceKind.VOLUME)
    labels = [ours.target.label, bare.target.label]
    instances = batch(
        seen("0021", labels[0], endpoint=True),
        seen("0022", labels[1]),
        seen("0024", OURS, endpoint=True),
        seen("0025", THEIRS, endpoint=True),
    )
    script = Script(
        "vast", ACCOUNT, instances, batch(volume("0023", disk.target.label))
    )
    offers = Offers()
    setup = ConnectionSetup(tmp_path / "key", lambda _: (), offers)
    report_of(installed_bound.root, script, connections=setup)
    assert offers.refs == ["0021"]
