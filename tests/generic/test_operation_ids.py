#!/usr/bin/env python3
# Exercise generated identity collisions through real first writes with make pytest.
"""Keep locks and publication atomic when either generated identity is unusable."""

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest
from attempt_support import INSTANCE, POLICY, prepared
from deletion_support import LIVE
from installation_support import install
from operation_support import busy, decision, object_path

from compute_ops.core.labels import tool_label
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_intent import Consent
from compute_ops.core.state.deletion_types import DeleteBudget
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.names import CheckedName
from compute_ops.core.state.operations import RentalStart, begin
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.creation_request import CreateRequest


def named(attempt_id: str) -> CreateRequest:
    """Offer an instance whose attempt takes this ID."""
    name = CheckedName(attempt_id, tool_label(POLICY.prefix, attempt_id))
    return replace(prepared(INSTANCE), name=name)


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("deleting", [False, True])
def test_collision_never_publishes_half_an_operation(
    tmp_path: Path,
    *,
    existing: bool,
    deleting: bool,
) -> None:
    first = install(tmp_path)
    candidate = uuid4()
    path = object_path(tmp_path, candidate.hex)
    if existing:
        path.touch(mode=0o600)
    request = (
        Consent(LIVE, DeleteBudget(1, 30), confirmed=True)
        if deleting
        else RentalStart(POLICY, named(candidate.hex))
    )
    reason = "Cannot secure" if existing else "collision"
    with writer(tmp_path) as owner, pytest.raises(StateError, match=reason):
        begin(owner, decision(owner, 1), request, generate=lambda: candidate)
    assert not busy(tmp_path, candidate.hex)
    assert local_evidence(tmp_path).observed == first
    with installation(tmp_path) as tree, snapshot(tree) as db:
        assert db.execute("SELECT count(*) FROM operation").fetchone() == (0,)
        assert db.execute("SELECT count(*) FROM attempt").fetchone() == (0,)
        assert db.execute("SELECT count(*) FROM deletion").fetchone() == (0,)


@pytest.mark.parametrize("initial", [True, False])
def test_invalid_uuid_source_cannot_publish(tmp_path: Path, *, initial: bool) -> None:
    first = install(tmp_path)
    valid = uuid4()
    invalid = UUID(int=0)
    candidates = iter([invalid] if initial else [valid])
    request = RentalStart(POLICY, named(invalid.hex))
    with writer(tmp_path) as owner, pytest.raises(StateError, match="version 4"):
        begin(owner, decision(owner, 1), request, generate=candidates.__next__)
    assert local_evidence(tmp_path).observed == first
    if initial:
        assert not list((tmp_path / "active" / "operations").iterdir())
    else:
        assert not busy(tmp_path, valid.hex)
