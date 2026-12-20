#!/usr/bin/env python3
# Exercise manual and recovered resource provenance with make pytest.
"""Ownership decisions must not imply payment, readiness or cleanup consent."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import EMPTY_PINS, INSTANCE, POLICY, identified, prepared
from state_support import ACCOUNT, SECOND, new_id, observed, staged

from compute_ops.core.state.attempts import mark_unclear
from compute_ops.core.state.confirmation import record_result
from compute_ops.core.state.creation_result import adopt_manual
from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.resources import Observation, Provenance, Target, recorded
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unresolved_attempts import unresolved
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("kind", list(ResourceKind))
def test_manual_adoption_has_no_accepted_terms_or_readiness(
    tmp_path: Path,
    kind: ResourceKind,
) -> None:
    path, owner, first = staged(tmp_path)
    label = POLICY.prefix + "_" + "a" * 32
    identity = ResourceId(ACCOUNT.provider, "id:001")
    evidence = Observation(Target(identity, kind, label), 1, EMPTY_PINS)
    with change(path, owner, first, ACCOUNT) as db:
        saved = adopt_manual(db, ACCOUNT, evidence, POLICY.prefix)
    assert saved.attempt_id is None
    assert saved.provenance is Provenance.MANUAL
    assert (saved.slot is not None) == (kind is ResourceKind.INSTANCE)
    with snapshot(path) as db:
        assert recorded(db, identity, kind) == saved
        assert db.execute("SELECT * FROM attempt").fetchall() == []
        assert db.execute("SELECT * FROM readiness").fetchall() == []
    with (
        pytest.raises(StateError, match="already recorded"),
        change(path, owner, observed(path), ACCOUNT) as db,
    ):
        adopt_manual(db, ACCOUNT, evidence, POLICY.prefix)


def test_manual_adoption_rejects_overlapping_label_prefixes(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    key = ResourceId(ACCOUNT.provider, "9")
    target = Target(key, INSTANCE.kind, "compute_ops_" + "0" * 32)
    with (
        pytest.raises(StateError, match="complete tool label"),
        change(path, owner, first, ACCOUNT) as db,
    ):
        adopt_manual(db, ACCOUNT, Observation(target, 1, EMPTY_PINS), "compute")


def test_later_match_preserves_terms_and_requires_cleanup(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    with change(path, owner, first, ACCOUNT) as db:
        old = start_rental(new_id(db), ACCOUNT, POLICY, prepared(INSTANCE), 1)
    with change(path, owner, observed(path), ACCOUNT) as db:
        mark_unclear(db, ACCOUNT, old.attempt_id, 2)
    result = replace(identified(old, "9", 3), provenance=Provenance.RECOVERED)
    current = observed(path)
    with (
        pytest.raises(StateError, match="linked attempt"),
        change(path, owner, current, ACCOUNT) as db,
    ):
        adopt_manual(db, ACCOUNT, result.observation, POLICY.prefix)
    with pytest.raises(StateError, match="verified provider"):
        record_result(path, owner, current, SECOND, result)
    saved = record_result(path, owner, current, ACCOUNT, result)
    assert saved.attempt_id == old.attempt_id
    assert saved.provenance is Provenance.RECOVERED
    with snapshot(path) as db:
        assert not unresolved(db)
        row = db.execute("SELECT stage, disposition FROM operation").fetchone()
        assert row == ("cleanup_instance", "unresolved")
