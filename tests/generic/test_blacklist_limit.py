#!/usr/bin/env python3
# Check how many machines one library add takes, for make pytest.
"""A thousand distinct machines at most, refused before state is opened."""

from itertools import count
from typing import TYPE_CHECKING

import pytest
from blacklist_support import revision
from state_fixtures import bind, viewed

from compute_ops.core.state.blacklist_reads import blacklist
from compute_ops.maintenance import MachineIds, blacklist_machines
from compute_ops.types import NoRecordsError

if TYPE_CHECKING:
    from pathlib import Path


def test_the_limit_is_checked_before_state_is_opened(tmp_path: Path) -> None:
    root = tmp_path / "state"
    ids = MachineIds.parse("1-1001")
    with pytest.raises(ValueError, match="1,001 machines"):
        blacklist_machines(root, "vast", ids, count().__next__)
    with pytest.raises(NoRecordsError):
        blacklist_machines(root, "vast", MachineIds.of(1), count().__next__)
    assert not root.exists()


def test_a_thousand_machines_are_added_and_one_more_is_not(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    before = revision(bound)
    too_many = MachineIds.parse("1-1001")
    with pytest.raises(ValueError, match="at most 1,000"):
        blacklist_machines(bound.root, "vast", too_many, count().__next__)
    assert revision(bound) == before
    ids = MachineIds.parse("1-600,500-1000")
    done = blacklist_machines(bound.root, "vast", ids, count().__next__)
    assert len(done.added) == 1000
    with viewed(bound.root) as db:
        assert blacklist(db) == done.added
