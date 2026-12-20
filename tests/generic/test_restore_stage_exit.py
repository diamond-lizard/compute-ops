#!/usr/bin/env python3
# A refusal when the pinned backup closes still removes the finished stage.
"""The backup is closed under the exclusive guard, inside the cleanup scope."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from restore_stage_fixtures import active_state, consistent
from restore_stage_site import destination, installed
from restore_stage_support import request, stage_dir

from compute_ops.core.state.publication_context import Destination
from compute_ops.core.state.restore_stage import stage_restore
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.publication_io import Publication


@dataclass(frozen=True, slots=True)
class Crowding(Destination):
    """After the final destination check, add an entry to the pinned backup."""

    backup: Path

    def verify(self, job: Publication, token: str | None) -> None:
        """Behave normally, then change the backup layout once a stage exists."""
        Destination.verify(self, job, token)
        if token is not None:
            (self.backup / "extra").write_bytes(b"x")


def test_backup_exit_refusal_after_a_good_build_removes_the_stage(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "dest"
    first = install(root)
    before = active_state(root, tmp_path / "before")
    with destination(tmp_path) as site:
        old = installed(site, first)
        where = Crowding(old.previous, old.active, old.inode, fx.backup)
        with pytest.raises(StateError, match="more entries than it declares"):
            stage_restore(
                site.owner, site.storage, fx.backup, fx.scratch, request(where)
            )
    assert (fx.backup / "extra").exists()
    assert stage_dir(root) == []
    assert active_state(root, tmp_path / "after") == before
    assert list(fx.scratch.iterdir()) == []
