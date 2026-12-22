#!/usr/bin/env python3
# Resume after an ambiguous exchange without inferring its effect.
"""An unproven publication is neither reported as installed nor as absent."""

import errno
from dataclasses import replace
from typing import TYPE_CHECKING

from assessment_run_support import Operator, ports, shown
from publication_support import storage
from restore_install_script import Script
from restore_install_support import Setup, run
from restore_stage_fixtures import consistent

from compute_ops.core.recovery.assess_results import NoRecovery
from compute_ops.core.recovery.install_published import PublicationUncertain
from compute_ops.core.recovery.resume_run import resume_recovery
from compute_ops.core.state.filesystem import native_filesystem

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.native_rename import Move


def test_an_unknown_exchange_is_not_reported_as_absent(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "state"
    native = native_filesystem()
    moved: list[Move] = []

    def rename(fd: int, src: str, dest: str, mode: Move) -> None:
        native.rename(fd, src, dest, mode)
        if dest == "active":
            moved.append(mode)

    def fail(fd: int) -> None:
        if moved:
            raise OSError(errno.EIO, "ambiguous effect")
        native.sync_directory(fd)

    fs = replace(native, rename=rename, sync_directory=fail)
    result = run(tmp_path, fx, Script(root), Setup(media=storage(tmp_path, fs)))
    assert isinstance(result, PublicationUncertain)
    script = shown()
    resumed = resume_recovery(root, ports(Operator(root), script))
    assert isinstance(resumed, NoRecovery)
    assert (resumed.determined, resumed.exit_status) == (False, 1)
    assert script.calls == []
