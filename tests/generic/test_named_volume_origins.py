#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_named_volume_origins.py
"""Origins and assessment findings carry the ID a volume create reply named."""

from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from state_fixtures import viewed
from volume_release_support import trial

from compute_ops.core.recovery.assess_history import _unresolved
from compute_ops.core.state.attempts import Attempt, AttemptStatus
from compute_ops.core.state.cleanup_origins import origins
from compute_ops.core.state.terms import Quote, VolumeTerms
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("named", ["77", None])
def test_the_origin_of_an_unresolved_volume_holds_its_named_id(
    tmp_path: Path, named: str | None
) -> None:
    found = trial(tmp_path, named=named)
    with viewed(found.bound.root) as db:
        origin = origins(db, found.attempt.op_id)[ResourceKind.VOLUME]
    expected = None if named is None else ResourceId("vast", named)
    assert origin.candidate == expected
    assert origin.attempt_id == found.attempt.attempt_id


@pytest.mark.parametrize("named", ["77", None])
def test_the_unresolved_finding_names_the_saved_unproven_id(named: str | None) -> None:
    terms = VolumeTerms(8, Decimal("0.09"), Decimal("0.001"), 20, named_id=named)
    saved = Attempt(
        "a1",
        "op1",
        "vast",
        "compute_ops_" + "a" * 32,
        AttemptStatus.UNCLEAR,
        Quote("capacity:01", "USD", terms),
        None,
        None,
    )
    expected = None if named is None else ResourceId("vast", named)
    assert _unresolved(saved).ref == expected
