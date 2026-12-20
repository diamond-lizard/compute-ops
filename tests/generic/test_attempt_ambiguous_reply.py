#!/usr/bin/env python3
# Exercise rejection after an ambiguous create reply.
"""An ambiguous reply must not be reclassified as a definite rejection."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import INSTANCE, POLICY, prepared
from state_support import ACCOUNT, new_id, observed, staged

from compute_ops.core.state.attempts import (
    mark_unclear,
)
from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.rejections import Rejection, reject
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unresolved_attempts import unresolved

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
