#!/usr/bin/env python3
# Refuse a publication that fails before the switch is visible.
"""A proven unpublished stage is removed; otherwise the residue is named."""

import errno
import os
from dataclasses import replace
from typing import TYPE_CHECKING

from publication_support import storage
from restore_install_script import Script
from restore_install_support import Setup, run
from restore_stage_fixtures import consistent

from compute_ops.core.recovery.install_kinds import RefusalKind
from compute_ops.core.recovery.install_results import Refused
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.layout_entries import MARKER, RECEIPT

if TYPE_CHECKING:
    from pathlib import Path


def test_failure_before_the_switch_is_a_refusal_naming_any_residue(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "state"
    native = native_filesystem()

    def fail(fd: int) -> None:
        sealed = any((s / MARKER).exists() for s in root.glob("stage-*"))
        outside = not os.path.samestat(root.stat(), os.fstat(fd))
        if sealed and outside and not (root / RECEIPT).exists():
            raise OSError(errno.EIO, "stage barrier failed")
        native.sync_directory(fd)

    media = storage(tmp_path, replace(native, sync_directory=fail))
    result = run(tmp_path, fx, Script(root), Setup(media=media))
    assert isinstance(result, Refused)
    assert result.kind is RefusalKind.STAGING
    assert not (root / "active").exists()
    left = list(root.glob("stage-*"))
    assert left == [] or result.path == left[0]
