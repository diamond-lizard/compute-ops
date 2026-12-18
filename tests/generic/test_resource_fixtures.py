#!/usr/bin/env python3
# Prove manual adoption, deletion and forgetting builders against public reads.
"""Settled and forgotten resources disappear; a mere absence keeps the record."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import INSTANCE
from rental_fixtures import running
from resource_fixtures import absent, adopted, destroyed, live
from state_fixtures import viewed

from vast_engine.identity import ResourceKind
from vast_engine.state.deletions import deletion
from vast_engine.state.resource_inventory import recorded_all
from vast_engine.state.resources import Provenance
from vast_engine.state.term_reads import accepted_terms

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound


def test_manual_resources_have_no_terms_and_are_ordered(installed_bound: Bound) -> None:
    bound = installed_bound
    disk = adopted(bound, "0011", ResourceKind.VOLUME)
    machine = adopted(bound, "0009", ResourceKind.INSTANCE, at=6)
    assert disk.provenance is Provenance.MANUAL
    assert (disk.attempt_id, disk.slot, machine.slot) == (None, None, 1)
    with viewed(bound.root) as db:
        assert recorded_all(db) == (machine, disk)
        assert accepted_terms(db, machine) is None


def test_rental_and_manual_records_coexist(installed_bound: Bound) -> None:
    bound = installed_bound
    with running(bound) as run:
        rented = run.confirm("0009")
    other = adopted(bound, "0010", ResourceKind.INSTANCE)
    assert (rented.slot, other.slot) == (1, 2)
    with viewed(bound.root) as db:
        assert recorded_all(db) == (rented, other)
        assert accepted_terms(db, rented) == INSTANCE


def test_confirmed_deletion_settles_the_record(installed_bound: Bound) -> None:
    bound = installed_bound
    item = adopted(bound, "0011", ResourceKind.VOLUME)
    intent = destroyed(bound, live(item))
    with viewed(bound.root) as db:
        assert recorded_all(db) == ()
        assert deletion(db, intent.delete_id).identity == item.target.identity


@pytest.mark.parametrize("forget", [False, True])
def test_only_a_confirmed_forget_removes_an_absent_record(
    installed_bound: Bound, *, forget: bool
) -> None:
    bound = installed_bound
    item = adopted(bound, "0011", ResourceKind.VOLUME)
    absent(bound, live(item), forget=forget)
    with viewed(bound.root) as db:
        assert recorded_all(db) == (() if forget else (item,))
