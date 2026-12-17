#!/usr/bin/env python3
# Exercise rejection after an ambiguous create reply.
"""An ambiguous reply must not be reclassified as a definite rejection."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import INSTANCE, POLICY, prepared
from state_support import ACCOUNT, new_id, observed, staged

from vast_engine.state.attempts import (
    mark_unclear,
)
from vast_engine.state.database import change, snapshot
from vast_engine.state.dispatch import start_rental
from vast_engine.state.rejections import Rejection, reject
from vast_engine.state.schema import StateError
from vast_engine.state.unresolved_attempts import unresolved

if TYPE_CHECKING:
    from pathlib import Path


def test_lost_reply_cannot_be_reclassified_as_a_rejection(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    with change(path, owner, first, ACCOUNT) as db:
        old = start_rental(new_id(db), ACCOUNT, POLICY, prepared(INSTANCE), 1)
    with change(path, owner, observed(path), ACCOUNT) as db:
        mark_unclear(db, ACCOUNT, old.attempt_id, 2)
    with (
        pytest.raises(StateError, match="unconfirmed"),
        change(path, owner, observed(path), ACCOUNT) as db,
    ):
        reject(db, ACCOUNT, old.attempt_id, Rejection.RATE_LIMIT, 3)
    with snapshot(path) as db:
        assert unresolved(db) == (old.attempt_id,)
