#!/usr/bin/env python3
# Check which saved records are gathered as contradicting sets.
"""Real state; each damage is one statement on the disposable database."""

from typing import TYPE_CHECKING

import pytest
from destroy_records import instance
from destroy_support import site
from resource_fixtures import adopted, destroyed, live
from restore_preflight_support import active_database, damage
from state_fixtures import viewed

from compute_ops.core.state.contradictory_records import contradictory_records
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.core.state.contradictory_records import Contradiction

ATTEMPT = "UPDATE attempt SET result_id = '8', candidate_id = NULL"
SLOT = "UPDATE resource SET slot = {} WHERE native_id = '{}'"


def found_in(place: Site) -> tuple[Contradiction, ...]:
    """Read the sets from one snapshot."""
    with viewed(place.access.root) as db:
        return contradictory_records(db)


def swap(place: Site) -> None:
    """Give records 9 and 12, in slots 1 and 2, each other's slot."""
    for slot, native in ((99, "9"), (1, "12"), (2, "9")):
        damage(active_database(place.access.root), SLOT.format(slot, native))


@pytest.mark.parametrize(
    ("sql", "named"),
    [("UPDATE resource SET native_id = '8'", "8"), (ATTEMPT, "9")],
    ids=["record", "attempt"],
)
def test_one_damaged_instance_is_one_set(tmp_path: Path, sql: str, named: str) -> None:
    place = site(tmp_path)
    instance(place)
    assert found_in(place) == ()
    damage(active_database(place.access.root), sql)
    (found,) = found_in(place)
    assert (found.ref.native_id, found.forcible) == (named, True)
    assert found.label is not None


def test_mixed_records_of_two_instances_are_one_set(tmp_path: Path) -> None:
    place = site(tmp_path)
    for native in ("9", "12"):
        adopted(place.bound, native, ResourceKind.INSTANCE)
    swap(place)
    (found,) = found_in(place)
    target = found.records.target
    assert target is not None
    natives = {row.native_id for row in (target, *found.records.others)}
    assert (natives, found.records.keys, found.label) == ({"9", "12"}, (), None)


def test_an_active_key_without_a_record_is_a_set(tmp_path: Path) -> None:
    place = site(tmp_path)
    adopted(place.bound, "9", ResourceKind.INSTANCE)
    damage(active_database(place.access.root), "DELETE FROM resource")
    (found,) = found_in(place)
    assert (found.ref.native_id, found.records.target, found.forcible) == (
        "9",
        None,
        True,
    )


def test_a_record_beside_an_active_key_of_its_id_is_named(tmp_path: Path) -> None:
    place = site(tmp_path)
    destroyed(place.bound, live(adopted(place.bound, "9", ResourceKind.INSTANCE)))
    database = active_database(place.access.root)
    damage(database, "UPDATE pin_slot SET state = 'retired'")
    adopted(place.bound, "9", ResourceKind.INSTANCE)
    damage(database, SLOT.format(1, "9"))
    (found,) = found_in(place)
    assert found.records.target is not None
    assert (found.ref.native_id, found.forcible) == ("9", True)
    assert [key.instance_id for key in found.records.keys] == ["9"]


def test_healthy_records_and_a_removal_alone_are_none(tmp_path: Path) -> None:
    place = site(tmp_path)
    destroyed(place.bound, live(adopted(place.bound, "9", ResourceKind.INSTANCE)))
    adopted(place.bound, "12", ResourceKind.INSTANCE)
    with viewed(place.access.root) as db:
        states = db.execute("SELECT state FROM pin_slot ORDER BY slot").fetchall()
    assert [row[0] for row in states] == ["removing", "active"]
    assert found_in(place) == ()
