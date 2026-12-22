#!/usr/bin/env python3
# Check retaining a confirmed historical instance is atomic and spares linked work.
"""Real restored rentals: a cut-off audit rolls back; the volume's evidence is kept."""

from typing import TYPE_CHECKING

from adoption_fixtures import Operator, named, run
from adoption_recovery_support import cut_off, facts, restored_incomplete
from adoption_support import FakePort
from attempt_support import INSTANCE, VOLUME
from destroy_records import fresh_rental
from destroy_recovery_support import restore
from destroy_support import site
from state_fixtures import viewed
from state_support import ACCOUNT

from compute_ops.core.recovery_permissions import recovery_pending
from compute_ops.core.state.recovery_checks import readiness_gaps
from compute_ops.core.state.retention import Retention, retain
from compute_ops.core.state.term_reads import accepted_terms
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path

    from compute_ops.core.state.resources import Observation
    from compute_ops.core.state.transactions import Stamp

HOST = ResourceKind.INSTANCE


def test_an_interrupted_instance_retention_rolls_back_and_can_be_repeated(
    tmp_path: Path,
) -> None:
    place, found = restored_incomplete(tmp_path)
    root, attempt = place.bound.root, found.attempt_id
    assert recovery_pending(root)
    assert attempt is not None
    with viewed(root) as db:
        assert readiness_gaps(db, attempt)
    before, target = facts(place), found.target

    def keep(db: sqlite3.Connection, expected: Stamp, live: Observation) -> object:
        chosen = Retention(attempt, target, (live,), confirmed=True)
        return retain(db, expected, ACCOUNT, chosen)

    cut_off(place, target, keep)
    assert facts(place) == before
    port = FakePort({(HOST, "9"): target.label})
    done = run(place, port, named(HOST, "9"), Operator().confirmation())
    assert done.resource == found
    assert facts(place)[3] != before[3]
    assert recovery_pending(root)


def test_retaining_an_instance_spares_its_linked_volume_and_readiness(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    disk, machine = fresh_rental(place)
    restore(place)
    root, attempt = place.bound.root, machine.attempt_id
    assert recovery_pending(root)
    assert attempt is not None
    with viewed(root) as db:
        assert accepted_terms(db, disk) == VOLUME
        assert accepted_terms(db, machine) == INSTANCE
        gaps = readiness_gaps(db, attempt)
    assert gaps
    before = facts(place)
    port, operator = FakePort({(HOST, "9"): machine.target.label}), Operator()
    done = run(place, port, named(HOST, "9"), operator.confirmation())
    after = facts(place)
    assert (done.resource, done.gaps) == (machine, gaps)
    assert all(after[index] == before[index] for index in (0, 1, 2, 4))
    assert after[3] != before[3]
    with viewed(root) as db:
        assert accepted_terms(db, disk) == VOLUME
    assert "capacity:01" not in operator.shown.getvalue()
    assert recovery_pending(root)
