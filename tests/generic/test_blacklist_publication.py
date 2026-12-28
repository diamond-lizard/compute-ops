#!/usr/bin/env python3
# Publish first state holding blacklist entries, and refuse a seal, for make pytest.
"""A new installation holds exactly the sealed entries, or nothing is published."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from blacklist_support import by_operator, by_program, revision
from publication_support import storage
from state_fixtures import Bound, viewed
from state_support import ACCOUNT

from compute_ops.core.state.blacklist_reads import blacklist
from compute_ops.core.state.blacklist_types import ProgramReport
from compute_ops.core.state.blacklist_writes import bounded
from compute_ops.core.state.database import initialize
from compute_ops.core.state.installation import guarded_installation
from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication import ensure_bound
from compute_ops.core.state.publication_context import Destination
from compute_ops.core.state.publication_initial import initial
from compute_ops.core.state.publication_stage import reserve
from compute_ops.core.state.publication_switch import commit_stage
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.blacklist_types import BlacklistEntry

ENTRY = by_operator()
ENTRIES = (ENTRY, by_operator(9))


@pytest.mark.parametrize(
    "entries",
    [(by_operator(),), (by_program(),), (by_operator(), by_program())],
    ids=["operator", "program", "both"],
)
def test_first_state_holds_the_entries_at_revision_one(
    tmp_path: Path, entries: tuple[BlacklistEntry, ...]
) -> None:
    root = tmp_path / "state"
    with writer(root, create=True) as owner:
        first = ensure_bound(owner, storage(tmp_path), lambda: ACCOUNT, entries)
    with viewed(root) as db:
        assert blacklist(db) == entries
    assert revision(Bound(root, ACCOUNT, first)) == 1


def test_first_state_stores_a_bounded_message_as_given(tmp_path: Path) -> None:
    # The cut ends right after an address which a letter kept from being masked.
    report = ProgramReport("41", "y" * 192 + " 1.2.3.4a")
    entry = bounded(replace(by_program(), report=report))
    assert bounded(entry) != entry
    test_first_state_holds_the_entries_at_revision_one(tmp_path, (entry,))


@pytest.mark.parametrize(
    ("stored", "expected"),
    [
        ((ENTRY,), ()),
        ((ENTRY,), (replace(ENTRY, reason="other"),)),
        ((), (ENTRY,)),
        ((ENTRY,), ENTRIES),
        (ENTRIES, (ENTRY,)),
        (ENTRIES, (ENTRY, replace(ENTRIES[1], reason="other"))),
    ],
    ids=["unexpected", "different", "absent", "missing", "extra", "second-differs"],
)
def test_the_seal_refuses_other_than_the_expected_entries(
    tmp_path: Path,
    stored: tuple[BlacklistEntry, ...],
    expected: tuple[BlacklistEntry, ...],
) -> None:
    media = storage(tmp_path)
    root = tmp_path / "state"
    with (
        writer(root, create=True) as owner,
        installation_guard(root, exclusive=owner, prepare=True) as guard,
    ):
        job = media.checked(guard)
        stage = reserve(job, Destination(None, None, None))
        with guarded_installation(guard, owner, stage=stage) as tree:
            first = initialize(tree.path, tree, ACCOUNT, stored)
        with pytest.raises(StateError, match="Publication seal mismatch"):
            commit_stage(job, stage, initial(first, ACCOUNT, expected))
    assert not (root / "active").exists()
