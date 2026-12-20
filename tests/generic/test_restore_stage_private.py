#!/usr/bin/env python3
# Stage only the private, digest-checked copies of backed-up pin files.
"""A copy changed after verification is refused before any byte reaches a stage."""

import stat
from typing import TYPE_CHECKING

import pytest
from restore_stage_fixtures import consistent
from restore_stage_site import destination, guarded

from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.publication_abandon import abandon
from compute_ops.core.state.publication_context import Destination
from compute_ops.core.state.publication_stage import reserve
from compute_ops.core.state.restore_stage_copy import copy_pins
from compute_ops.core.state.restore_stage_private import copy_private, private_path
from compute_ops.core.state.restore_verify import opened_backup

if TYPE_CHECKING:
    from pathlib import Path


def test_backup_pin_changed_after_verification_is_never_copied(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    path = fx.backup / "known-hosts" / fx.slot
    size = len(path.read_bytes())
    with opened_backup(fx.backup, fx.scratch) as opened:
        path.write_bytes(b"x" * size)
        with pytest.raises(SnapshotMismatchError, match="differ from the manifest"):
            copy_private(opened.source, opened.space, opened.pins)
        assert list(opened.space.path.glob("pin-*")) == []


def test_private_pin_copy_changed_before_staging_is_never_copied(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    with (
        destination(tmp_path) as site,
        guarded(site) as job,
        opened_backup(fx.backup, fx.scratch) as opened,
    ):
        copy_private(opened.source, opened.space, opened.pins)
        private = private_path(opened.space, fx.slot)
        assert stat.S_IMODE(private.stat().st_mode) == 0o600
        private.write_bytes(b"x" * private.stat().st_size)
        held = reserve(job, Destination(None, None, None))
        with pytest.raises(SnapshotMismatchError, match="differs from the verified"):
            copy_pins(job, held, opened.space, opened.pins)
        folder = job.guard.root / held.name / "known-hosts"
        assert list(folder.iterdir()) == []
        abandon(job, held.token, held.inode)
