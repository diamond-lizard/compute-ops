#!/usr/bin/env python3
# Check a bootstrap syncs the slot file and directory before trusting its key.
"""Tests that no key is recorded until the file and directory are durable."""

from typing import TYPE_CHECKING

import pytest
from bootstrap_support import run_of, target_of, wiring
from fake_openssh import FakeOpenSsh
from fake_waiting import FakeClock
from readiness_support import account
from slot_sync_support import SlotSync, running_synced
from state_fixtures import bind, viewed

from compute_ops.core.state.pins import host_key, pending_pin
from compute_ops.core.state.schema import StateError
from compute_ops.providers.vast.readiness_bootstrap import bootstrap_ready

if TYPE_CHECKING:
    from pathlib import Path

CLEAN = ["dir", "file", "dir"]


def test_the_file_and_the_directory_are_synced_before_the_key_is_committed(
    tmp_path: Path,
) -> None:
    bound = bind(tmp_path)
    sync = SlotSync(bound.root)
    with running_synced(bound, sync) as run:
        instance = run.confirm("4242")
        args = (account(), run_of(run), instance, target_of(instance))
        seen = bootstrap_ready(*args, wiring(FakeOpenSsh(), FakeClock()))
    assert sync.events == [
        ("dir", False),
        ("file", False),
        ("dir", False),
    ]
    with viewed(bound.root) as db:
        saved = host_key(db, 1)
    assert saved is not None
    assert saved.file == seen


@pytest.mark.parametrize(
    ("fail", "message", "events"),
    [
        (("file", 1), "pin file", ["dir", "file"]),
        (("dir", 2), "known-hosts directory", CLEAN),
    ],
)
def test_a_failed_sync_commits_no_key_and_a_rerun_settles(
    tmp_path: Path, fail: tuple[str, int], message: str, events: list[str]
) -> None:
    bound = bind(tmp_path)
    sync = SlotSync(bound.root, fail)
    fake = FakeOpenSsh()
    with running_synced(bound, sync) as run:
        instance = run.confirm("4242")
        args = (account(), run_of(run), instance, target_of(instance))
        with pytest.raises(StateError, match=message):
            bootstrap_ready(*args, wiring(fake, FakeClock()))
        assert [kind for kind, _ in sync.events] == events
        with viewed(bound.root) as db:
            assert host_key(db, 1) is None
            assert pending_pin(db, 1) is not None
        sync.fail = None
        seen = bootstrap_ready(*args, wiring(fake, FakeClock()))
    assert seen.fingerprint == "SHA256:first"
    with viewed(bound.root) as db:
        assert host_key(db, 1) is not None
        assert pending_pin(db, 1) is None


def test_a_resume_after_a_failed_reservation_sync_syncs_the_directory_again(
    tmp_path: Path,
) -> None:
    bound = bind(tmp_path)
    sync = SlotSync(bound.root, ("dir", 1))
    with running_synced(bound, sync) as run:
        instance = run.confirm("4242")
        args = (account(), run_of(run), instance, target_of(instance))
        with pytest.raises(StateError, match="known-hosts directory"):
            bootstrap_ready(*args, wiring(FakeOpenSsh(), FakeClock()))
        assert [kind for kind, _ in sync.events] == ["dir"]
        sync.fail = None
        bootstrap_ready(*args, wiring(FakeOpenSsh(), FakeClock()))
    assert [kind for kind, _ in sync.events] == ["dir", "dir", "file", "dir"]
