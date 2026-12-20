#!/usr/bin/env python3
# Revalidate the verified private pin bytes once the exclusive guard is held.
"""A copy changed between the local reader and the guard is never preserved."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

import pytest
from pin_support import fingerprints
from restore_stage_fixtures import consistent
from restore_stage_site import destination
from restore_stage_support import request, stage_dir

from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.publication_context import Storage
from compute_ops.core.state.restore_stage import stage_restore

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.installation_guard import Guard
    from compute_ops.core.state.publication_io import Publication


@dataclass(frozen=True, slots=True, kw_only=True)
class Altering(Storage):
    """Change the private pin copies at the moment the exclusive guard is held."""

    scratch: Path

    def checked(self, guard: Guard) -> Publication:
        """Alter every private copy to same-sized other bytes, then qualify."""
        for copy in self.scratch.glob("restore-verify-*/pin-*"):
            copy.write_bytes(b"x" * copy.stat().st_size)
        return Storage.checked(self, guard)


def test_private_copy_changed_before_the_exclusive_section_is_not_preserved(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    seen: list[Path] = []

    def reader(path: Path) -> tuple[str, ...]:
        seen.append(path)
        return fingerprints(path)

    with destination(tmp_path) as site:
        base = site.storage
        media = Altering(
            fs=base.fs,
            anchors=base.anchors,
            protected=base.protected,
            input_stat=base.input_stat,
            scratch=fx.scratch,
        )
        asked = request(reader=reader)
        with pytest.raises(SnapshotMismatchError, match="differs from the verified"):
            stage_restore(site.owner, media, fx.backup, fx.scratch, asked)
    root = tmp_path / "dest"
    assert len(seen) == 1
    assert stage_dir(root) == []
    assert not (root / "active").exists()
    assert list(fx.scratch.iterdir()) == []
