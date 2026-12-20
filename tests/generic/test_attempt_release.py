#!/usr/bin/env python3
# Exercise operator settlement and late label discovery with make pytest.
"""Release is a deliberate acceptance of risk, not proof of non-creation."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH, INSTANCE, POLICY, VOLUME, prepared
from state_support import ACCOUNT, SECOND, new_id, observed, staged

from compute_ops.core.state.attempts import (
    AttemptStatus,
    mark_unclear,
    read_attempt,
)
from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.release_evidence import (
    Release,
    ReleaseReason,
    Settlement,
    released_label,
)
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.settlement import release_attempt
from compute_ops.core.state.unresolved_attempts import unresolved
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.rental import Rental
    from compute_ops.core.state.terms import Quote


@pytest.mark.parametrize(
    ("policy", "quote", "reason"),
    [
        (FRESH, VOLUME, ReleaseReason.SETTLEMENT),
        (POLICY, INSTANCE, ReleaseReason.SETTLEMENT),
        (POLICY, INSTANCE, ReleaseReason.RETRY),
        (POLICY, INSTANCE, ReleaseReason.QUIT),
    ],
)
def test_release_retains_exact_late_label_without_authorizing_replay(
    tmp_path: Path, policy: Rental, quote: Quote, reason: ReleaseReason
) -> None:
    path, owner, first = staged(tmp_path)
    with change(path, owner, first, ACCOUNT) as db:
        old = start_rental(new_id(db), ACCOUNT, policy, prepared(quote), 1)
    evidence = Settlement(
        old.attempt_id, quote.kind, old.label, negative=True, decision=reason
    )
    if reason is not ReleaseReason.SETTLEMENT:
        with change(path, owner, observed(path), ACCOUNT) as db:
            mark_unclear(db, ACCOUNT, old.attempt_id, 2)
    with change(path, owner, observed(path), ACCOUNT) as db:
        release_attempt(db, ACCOUNT, evidence, 3)
    after = observed(path)
    with change(path, owner, after, ACCOUNT) as db:
        release_attempt(db, ACCOUNT, evidence, 4)
    assert observed(path) == after
    with snapshot(path) as db:
        assert not unresolved(db)
        assert read_attempt(db, old.attempt_id).status is AttemptStatus.RELEASED
        assert db.execute("SELECT count(*) FROM attempt").fetchone() == (1,)
        found = released_label(db, ACCOUNT.provider, quote.kind, old.label)
        assert found == Release(old.attempt_id, 3, reason)
        assert released_label(db, SECOND.provider, quote.kind, old.label) is None
        assert released_label(db, ACCOUNT.provider, quote.kind, old.label[2:]) is None
        other = next(k for k in ResourceKind if k != quote.kind)
        assert released_label(db, ACCOUNT.provider, other, old.label) is None


def test_release_requires_exact_target_consent_and_absence(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    with change(path, owner, first, ACCOUNT) as db:
        old = start_rental(new_id(db), ACCOUNT, FRESH, prepared(VOLUME), 1)
    answer = Settlement(
        old.attempt_id,
        VOLUME.kind,
        old.label,
        negative=True,
        decision=ReleaseReason.SETTLEMENT,
    )
    current = observed(path)
    for evidence in (
        replace(answer, negative=False),
        replace(answer, decision=None),
        replace(answer, label="wrong"),
        replace(answer, kind=ResourceKind.INSTANCE),
        replace(answer, decision=ReleaseReason.RETRY),
    ):
        with pytest.raises(StateError), change(path, owner, current, ACCOUNT) as db:
            release_attempt(db, ACCOUNT, evidence, 2)
    with snapshot(path) as db:
        assert unresolved(db) == (old.attempt_id,)
        assert released_label(db, ACCOUNT.provider, VOLUME.kind, old.label) is None
