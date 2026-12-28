#!/usr/bin/env python3
# Kill a first publication holding blacklist entries, with make pytest.
"""It leaves no state, or state with every listed machine."""

from contextlib import nullcontext
from typing import TYPE_CHECKING

import pytest
from blacklist_support import by_operator
from publication_process import kill_writer
from publication_support import storage
from state_fixtures import viewed

from compute_ops.core.state.blacklist_reads import blacklist
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication import finish_publication
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

ENTRIES = (by_operator(), by_operator(9))
UNPUBLISHED = ["reserving", "reserved", "committing", "committed", "prepared"]
PUBLISHED = ["renamed", "synced", "switched", "stable-visible", "stable"]


@pytest.mark.parametrize("phase", UNPUBLISHED + PUBLISHED)
def test_a_crash_leaves_no_state_or_the_listed_machines(
    tmp_path: Path, phase: str
) -> None:
    root = tmp_path / "state"
    kill_writer(root, phase, ENTRIES)
    stuck = phase in ("reserved", "committing", "committed")
    refusal = pytest.raises(StateError, match="preserve") if stuck else nullcontext()
    with writer(root) as owner, refusal:
        finish_publication(owner, storage(tmp_path))
    if phase in UNPUBLISHED:
        assert not (root / "active").exists()
        return
    with viewed(root) as db:
        assert blacklist(db) == ENTRIES
