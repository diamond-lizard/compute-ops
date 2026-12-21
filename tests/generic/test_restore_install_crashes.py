#!/usr/bin/env python3
# Kill a real restoration child around the active exchange with make pytest.
"""A confirmed barrier is required; durable state alone decides the outcome."""

from typing import TYPE_CHECKING

from publication_process import kill_child
from publication_support import storage
from restore_install_crash_facts import installed, kept
from restore_install_crash_support import CLOCK, run
from restore_install_crash_world import OUTGOING, build
from restore_verify_support import tree

from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication import finish_publication
from compute_ops.core.state.publication_receipt import Stable

if TYPE_CHECKING:
    from pathlib import Path


def test_kill_before_exchange_keeps_the_original_and_raises_no_gate(
    tmp_path: Path,
) -> None:
    world = build(tmp_path)
    root = world.root
    old, backup = installed(root), tree(world.job.source)
    assert old.gate == []
    kill_child(run, root, "prepared", world.job)
    assert installed(root) == old
    media = storage(tmp_path)
    with writer(root) as owner:
        assert finish_publication(owner, media) is None
        assert finish_publication(owner, media) == world.first
    found = inspect_installation(root)
    assert found.observed == world.first
    assert found.recovery is None
    assert installed(root) == old
    assert kept(root) == world.kept
    assert not list(root.glob("stage-*"))
    assert tree(world.job.source) == backup


def test_kill_after_exchange_finishes_one_gated_restored_tree(tmp_path: Path) -> None:
    world = build(tmp_path)
    root = world.root
    old, backup = installed(root), tree(world.job.source)
    assert old.gate == old.deletes == old.tries == []
    assert list(old.pins.values()) == [OUTGOING]
    kill_child(run, root, "renamed", world.job)
    exposed = installed(root)
    retired = [(*row[:-1], CLOCK) for row in world.deletes]
    assert exposed.gate != []
    assert exposed.deletes == retired
    assert exposed.tries == world.tries
    assert exposed.pins == {}
    assert exposed.identity[0][0] not in (old.identity[0][0], world.backup_id)
    media = storage(tmp_path)
    with writer(root) as owner:
        finished = finish_publication(owner, media)
        repeated = finish_publication(owner, media)
    assert finished is not None
    assert finished != world.first
    assert repeated == finished
    found = inspect_installation(root)
    assert found.observed == finished
    assert found.recovery is not None
    assert found.recovery.current == finished
    assert isinstance(found.layout.receipt, Stable)
    assert found.layout.active == finished.installation_id
    after = installed(root)
    assert after.identity == [(finished.installation_id, finished.revision)]
    assert after.gate == [(found.recovery.snapshot_id, CLOCK, None)]
    assert (after.deletes, after.tries, after.pins) == exposed[2:]
    assert kept(root) == world.kept
    assert not list(root.glob("stage-*"))
    assert tree(world.job.source) == backup
