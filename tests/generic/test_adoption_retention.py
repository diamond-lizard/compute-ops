#!/usr/bin/env python3
# Check both restored retention paths: an unresolved attempt and an incomplete instance.
"""Only in recovery, only the named ID, keeping terms and inventing no readiness."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator, named, run
from adoption_recovery_support import facts, restored_incomplete, restored_unresolved
from adoption_support import FakePort
from recovery_execution_support import actions
from recovery_site_checks import require_settled_site
from state_fixtures import viewed

from compute_ops.core.recovery_permissions import recovery_pending
from compute_ops.core.state.adoption_lookup import Disposition
from compute_ops.core.state.attempts import AttemptStatus, read_attempt
from compute_ops.core.state.pins import host_key
from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.resources import Provenance
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

INSTANCE, VOLUME = ResourceKind.INSTANCE, ResourceKind.VOLUME
KINDS = [(INSTANCE, "9"), (VOLUME, "11")]


@pytest.mark.parametrize(("kind", "native"), KINDS)
def test_a_restored_attempt_is_retained_keeping_terms_and_inventing_nothing(
    tmp_path: Path, kind: ResourceKind, native: str
) -> None:
    place, attempt = restored_unresolved(tmp_path, kind)
    operator, port = Operator(), FakePort({(kind, native): attempt.label})
    done = run(place, port, named(kind, native), operator.confirmation())
    saved = done.resource
    assert done.disposition is Disposition.RESTORED_ATTEMPT
    assert (saved.provenance, saved.attempt_id) == (
        Provenance.RESTORED,
        attempt.attempt_id,
    )
    assert actions(place.bound.root) == ["retain"]
    assert recovery_pending(place.bound.root)
    with viewed(place.bound.root) as db:
        now = read_attempt(db, attempt.attempt_id)
        assert (now.status, now.result_id, now.quote) == (
            AttemptStatus.CONFIRMED,
            native,
            attempt.quote,
        )
        marked = db.execute("SELECT retained_at IS NOT NULL FROM rental").fetchone()
        assert marked == ((1,) if kind is INSTANCE else (0,))
        if saved.slot is not None:
            assert not readiness(db, attempt.attempt_id).ready
            assert host_key(db, saved.slot) is None
    assert f"Historical attempt: {attempt.attempt_id}" in operator.shown.getvalue()


@pytest.mark.parametrize(("kind", "native"), KINDS)
@pytest.mark.parametrize("duplicate", [False, True])
def test_only_the_named_unique_live_match_is_ever_retained(
    tmp_path: Path, kind: ResourceKind, native: str, *, duplicate: bool
) -> None:
    place, attempt = restored_unresolved(tmp_path, kind)
    before = facts(place)
    live = {(kind, "7"): attempt.label}
    if duplicate:
        live[kind, native] = attempt.label
    with pytest.raises(StateError, match=r"duplicates|not on the account"):
        run(place, FakePort(live), named(kind, native), Operator().confirmation())
    assert facts(place) == before


def test_an_incomplete_restored_instance_is_retained_once_without_new_evidence(
    tmp_path: Path,
) -> None:
    place, found = restored_incomplete(tmp_path)
    with pytest.raises(StateError, match="readiness"):
        require_settled_site(place)
    before = facts(place)
    port = FakePort({(INSTANCE, "9"): found.target.label})
    done = run(place, port, named(INSTANCE, "9"), Operator().confirmation())
    assert done.disposition is Disposition.RETAINED_INSTANCE
    assert done.resource == found
    assert done.gaps == ("SSH readiness", "host-key pin")
    after = facts(place)
    for index in (0, 1, 2, 4):
        assert after[index] == before[index]
    assert after[3] != before[3]
    require_settled_site(place)
    assert recovery_pending(place.bound.root)
    with pytest.raises(StateError, match="already recorded"):
        run(place, port, named(INSTANCE, "9"), Operator().confirmation())
