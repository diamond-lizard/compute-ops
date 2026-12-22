#!/usr/bin/env python3
# Check an interrupted adoption or retention commits nothing, then succeeds cleanly.
"""A trigger stops the audit after the record; only an instance marks its rental."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator, named, run
from adoption_recovery_support import cut_off, facts, manual, restored_unresolved
from adoption_support import LABEL, FakePort
from attempt_support import FRESH, INSTANCE, POLICY, VOLUME, identified, prepared
from deletion_support import empty_ledger
from destroy_recovery_support import restore
from destroy_support import site
from recovery_support import install
from state_support import ACCOUNT, new_id

from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.resources import Target
from compute_ops.core.state.retention import Retention, retain
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path

    from compute_ops.core.state.rental import Rental
    from compute_ops.core.state.resources import Observation
    from compute_ops.core.state.terms import Quote
    from compute_ops.core.state.transactions import Stamp

KINDS = [(ResourceKind.INSTANCE, "9"), (ResourceKind.VOLUME, "11")]


@pytest.mark.parametrize(("kind", "native"), KINDS)
def test_an_interrupted_manual_adoption_leaves_nothing_and_can_be_repeated(
    tmp_path: Path, kind: ResourceKind, native: str
) -> None:
    place = site(tmp_path)
    restore(place)
    before = facts(place)
    target = Target(ResourceId("vast", native), kind, LABEL)
    cut_off(place, target, manual)
    assert facts(place) == before
    port, operator = FakePort({(kind, native): LABEL}), Operator()
    done = run(place, port, named(kind, native), operator.confirmation())
    assert done.resource.target == target


@pytest.mark.parametrize(("kind", "native"), KINDS)
def test_an_interrupted_retention_settles_nothing_and_can_be_repeated(
    tmp_path: Path, kind: ResourceKind, native: str
) -> None:
    place, attempt = restored_unresolved(tmp_path, kind)
    before = facts(place)
    target = Target(ResourceId("vast", native), kind, attempt.label)

    def keep(db: sqlite3.Connection, expected: Stamp, live: Observation) -> object:
        chosen = Retention(attempt.attempt_id, target, (live,), confirmed=True)
        return retain(db, expected, ACCOUNT, chosen)

    cut_off(place, target, keep)
    assert facts(place) == before
    port = FakePort({(kind, native): attempt.label})
    done = run(place, port, named(kind, native), Operator().confirmation())
    assert done.resource.attempt_id == attempt.attempt_id


@pytest.mark.parametrize(
    ("policy", "quote", "marked"), [(POLICY, INSTANCE, 1), (FRESH, VOLUME, 0)]
)
def test_only_retaining_an_instance_marks_its_rental_as_waived(
    tmp_path: Path, policy: Rental, quote: Quote, marked: int
) -> None:
    ledger = empty_ledger(tmp_path)
    with ledger.write() as db:
        old = start_rental(new_id(db), ACCOUNT, policy, prepared(quote), 1)
    gate = install(ledger)
    live = identified(old, "007", 102).observation
    chosen = Retention(old.attempt_id, live.target, (live,), confirmed=True)
    with connection(ledger.path, ledger.owner) as db:
        retain(db, gate.current, ACCOUNT, chosen)
    with snapshot(ledger.path) as db:
        row = db.execute("SELECT retained_at IS NOT NULL FROM rental").fetchone()
        assert row == (marked,)
