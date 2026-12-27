#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_real_root.py
"""A linked state directory is resolved once; unusable paths are refused."""

from typing import TYPE_CHECKING

import pytest
from link_support import linked
from pin_support import fingerprints

from compute_ops.core.state.schema import StateError
from compute_ops.core.state.state_root import real_root
from compute_ops.maintenance import backup_state, migrate_state

if TYPE_CHECKING:
    from pathlib import Path


def test_links_are_followed_and_absent_parts_appended(tmp_path: Path) -> None:
    disk = tmp_path / "disk"
    (disk / "state").mkdir(parents=True)
    ancestor = linked(tmp_path / "ancestor", disk)
    final = linked(tmp_path / "final", disk / "state")
    assert real_root(ancestor / "state") == disk / "state"
    assert real_root(final) == disk / "state"
    assert real_root(ancestor / "new" / "state") == disk / "new" / "state"
    assert not (disk / "new").exists()


@pytest.mark.parametrize(
    "name",
    [
        "broken",
        "broken/state",
        "loop",
        "loop/state",
        "file",
        "file/state",
        "a/../state",
    ],
)
def test_an_unusable_path_is_refused_and_nothing_is_created(
    tmp_path: Path, name: str
) -> None:
    linked(tmp_path / "broken", tmp_path / "gone")
    linked(tmp_path / "loop", tmp_path / "loop")
    (tmp_path / "file").write_text("", encoding="utf-8")
    before = sorted(tmp_path.iterdir())
    with pytest.raises(StateError, match=r"(?i)state directory"):
        real_root(tmp_path / name)
    assert sorted(tmp_path.iterdir()) == before


def test_library_maintenance_refuses_a_broken_link(tmp_path: Path) -> None:
    root = linked(tmp_path / "broken", tmp_path / "gone")
    with pytest.raises(StateError, match="Cannot use state directory"):
        backup_state(root, fingerprints)
    with pytest.raises(StateError, match="Cannot use state directory"):
        migrate_state(root, lambda _: True, fingerprints)
    assert not (tmp_path / "gone").exists()
