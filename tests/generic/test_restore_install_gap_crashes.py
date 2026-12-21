#!/usr/bin/env python3
# Kill a real restoration of an unreadable outgoing tree around the exchange.
"""The acknowledged uncertainty is a durable fact of the new gated installation."""

from typing import TYPE_CHECKING

from publication_process import kill_child
from publication_support import storage
from restore_install_crash_facts import installed, kept, outgoing
from restore_install_crash_support import CLOCK, run
from restore_install_crash_world import OUTGOING, build
from restore_verify_support import tree

from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout import inspect_layout
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication import finish_publication
from compute_ops.core.state.publication_receipt import Stable

if TYPE_CHECKING:
    from pathlib import Path


def test_kill_before_exchange_keeps_the_unreadable_original(tmp_path: Path) -> None:
    world = build(tmp_path, gap=True)
    root = world.root
    old, backup = outgoing(root), tree(world.job.source)
    kill_child(run, root, "prepared", world.job)
    with writer(root) as owner:
        assert finish_publication(owner, storage(tmp_path)) is None
    with installation_guard(root) as guard:
        layout = inspect_layout(guard)
    assert isinstance(layout.receipt, Stable)
    assert (layout.active, layout.stage) == (world.first.installation_id, None)
    assert outgoing(root) == old
    assert not (root / "active" / DATABASE).exists()
    assert kept(root) == world.kept
    assert tree(world.job.source) == backup


def test_kill_after_exchange_records_the_acknowledged_gap(tmp_path: Path) -> None:
    world = build(tmp_path, gap=True)
    root = world.root
    old, backup = outgoing(root), tree(world.job.source)
    assert list(old[1].values()) == [OUTGOING]
    kill_child(run, root, "renamed", world.job)
    exposed = installed(root)
    retired = [(*row[:-1], CLOCK) for row in world.deletes]
    assert (exposed.deletes, exposed.tries) == (retired, world.tries)
    assert exposed.pins == {}
    expected = f"database:missing:{root / 'active' / DATABASE}:-"
    assert exposed.gate[0][2] == expected
    assert exposed.identity[0][0] not in (world.first.installation_id, world.backup_id)
    with writer(root) as owner:
        finished = finish_publication(owner, storage(tmp_path))
    assert finished is not None
    assert finished != world.first
    found = inspect_installation(root)
    assert found.observed == finished
    assert found.recovery is not None
    assert found.recovery.current == finished
    assert isinstance(found.layout.receipt, Stable)
    assert found.layout.active == finished.installation_id
    assert found.recovery.inspection_gap == expected
    assert installed(root).gate == [(found.recovery.snapshot_id, CLOCK, expected)]
    assert kept(root) == world.kept
    assert not list(root.glob("stage-*"))
    assert tree(world.job.source) == backup
