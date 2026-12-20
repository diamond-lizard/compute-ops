#!/usr/bin/env python3
# Check operator settlement after volume cleanup exhaustion with make pytest.
"""An in-use refusal contradicts an otherwise negative instance lookup."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from cleanup_support import exhausted_disk, possible_instance, rechecked
from deletion_support import LIVE
from state_support import ACCOUNT, observed

from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.release_evidence import (
    Release,
    ReleaseReason,
    Settlement,
    released_label,
)
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.settlement import release_attempt
from compute_ops.core.state.unresolved_attempts import unresolved

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("decision", [ReleaseReason.RETRY, ReleaseReason.QUIT])
def test_exhaustion_cannot_release_an_unclear_instance(
    tmp_path: Path,
    decision: ReleaseReason,
) -> None:
    ledger, sent = possible_instance(tmp_path)
    exhausted_disk(ledger, sent)
    answer = Settlement(
        sent.attempt_id,
        LIVE.kind,
        sent.label,
        negative=True,
        decision=decision,
    )
    before = observed(ledger.path)
    with pytest.raises(StateError, match="in use"), ledger.write() as db:
        release_attempt(db, ACCOUNT, answer, 31)
    assert observed(ledger.path) == before
    with snapshot(ledger.path) as db:
        assert unresolved(db) == (sent.attempt_id,)
        assert released_label(db, ACCOUNT.provider, LIVE.kind, sent.label) is None
    manual = replace(answer, decision=ReleaseReason.SETTLEMENT)
    with pytest.raises(StateError, match="negative"), ledger.write() as db:
        release_attempt(db, ACCOUNT, replace(manual, negative=False), 32)
    with ledger.write() as db:
        release_attempt(db, ACCOUNT, manual, 33)
    with snapshot(ledger.path) as db:
        assert not unresolved(db)
        saved = released_label(db, ACCOUNT.provider, LIVE.kind, sent.label)
        assert saved == Release(sent.attempt_id, 33, ReleaseReason.SETTLEMENT)
        assert read_attempt(db, sent.attempt_id).result_id is None


def test_later_refusal_does_not_clear_in_use_but_removal_does(tmp_path: Path) -> None:
    ledger, sent = possible_instance(tmp_path)
    exhausted_disk(ledger, sent)
    retry = Settlement(
        sent.attempt_id,
        LIVE.kind,
        sent.label,
        negative=True,
        decision=ReleaseReason.RETRY,
    )
    explicit = ledger.authorize(rechecked(ledger, sent), 1)
    ledger.reply(ledger.charge(explicit, rechecked(ledger, sent)), Reply.REFUSED)
    with pytest.raises(StateError, match="in use"), ledger.write() as db:
        release_attempt(db, ACCOUNT, retry, 35)
    removal = ledger.authorize(rechecked(ledger, sent), 1)
    ledger.reply(ledger.charge(removal, rechecked(ledger, sent)), Reply.DELETED)
    with snapshot(ledger.path) as db:
        assert unresolved(db) == (sent.attempt_id,)
    with ledger.write() as db:
        release_attempt(db, ACCOUNT, retry, 40)
    with snapshot(ledger.path) as db:
        assert not unresolved(db)
        saved = released_label(db, ACCOUNT.provider, LIVE.kind, sent.label)
        assert saved == Release(sent.attempt_id, 40, ReleaseReason.RETRY)
