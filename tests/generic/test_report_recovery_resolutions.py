#!/usr/bin/env python3
# Check resolutions are listed only from recorded actions and reflect in inventory.
"""Audit rows label resolutions; restored resources alone never do."""

from typing import TYPE_CHECKING

from adoption_fixtures import Operator, named, run
from adoption_recovery_support import restored_incomplete
from adoption_support import FakePort
from port_support import forget_absent
from recovery_report_support import (
    INSTANCE,
    disk,
    fresh_unclear_instance,
    listing,
    live,
)
from report_recovery_support import build, document, markdown, part, row_of

if TYPE_CHECKING:
    from pathlib import Path


def test_only_recorded_actions_are_listed_as_resolutions(tmp_path: Path) -> None:
    place, found = restored_incomplete(tmp_path)
    script = listing(place.bound.account, (live(found.target.label, None),))
    assert document(build(place.bound.root, script))["recovery_resolutions"] == []
    port = FakePort({(INSTANCE, "9"): found.target.label})
    run(place, port, named(INSTANCE, "9"), Operator().confirmation())
    report = build(place.bound.root, script)
    (shown,) = document(report)["recovery_resolutions"]
    assert (shown["action"], shown["kind"], shown["qualified_id"]) == (
        "retain",
        "instance",
        "vast:9",
    )
    assert shown["attempt_id"] == found.attempt_id
    table = part(markdown(report), "Recovery resolutions")
    assert "retain" in table
    assert "vast:9" in table


def test_a_forgotten_record_leaves_the_inventory_and_is_audited(
    tmp_path: Path,
) -> None:
    place, found = restored_incomplete(tmp_path)
    account = place.bound.account
    shown = listing(account, (live(found.target.label, None),))
    assert row_of(build(place.bound.root, shown))["recorded"] is True
    forget_absent(place, INSTANCE, "9", Operator().confirmation())
    gone = build(place.bound.root, listing(account))
    assert document(gone)["resources"] == []
    audited = document(gone)["recovery_resolutions"]
    assert [a["action"] for a in audited] == ["forget", "dispose"]
    assert {(a["kind"], a["qualified_id"]) for a in audited} == {("instance", "vast:9")}
    again = row_of(build(place.bound.root, shown))
    assert (again["recorded"], again["provenance"], again["history"]) == (
        False,
        None,
        None,
    )


def test_an_unresolved_creation_stays_visible_until_its_match_is_retained(
    tmp_path: Path,
) -> None:
    place, stored, sent = fresh_unclear_instance(tmp_path)
    account, root = place.bound.account, place.bound.root
    volume = disk(stored.target.label)
    before = build(root, listing(account, (), (volume,)))
    open_kinds = [
        i.kind for i in before.issues if i.type.value == "unresolved_creation"
    ]
    assert (open_kinds, before.reconcile_exit) == ([INSTANCE], 4)
    port = FakePort({(INSTANCE, "9"): sent.label})
    run(place, port, named(INSTANCE, "9"), Operator().confirmation())
    after = build(root, listing(account, (live(sent.label, None),), (volume,)))
    assert [i for i in after.issues if i.type.value == "unresolved_creation"] == []
    (kept,) = (r for r in document(after)["resources"] if r["kind"] == "volume")
    assert (kept["provenance"], kept["history"]) == ("rental", None)
    assert kept["terms"] == row_of(before)["terms"]
