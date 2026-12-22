#!/usr/bin/env python3
# Resume after a failed disposal without finishing or replaying it.
"""A switched restore stays pending with its disposal diagnostic."""

import errno
import os
from dataclasses import replace
from typing import TYPE_CHECKING

from assessment_run_support import Operator, ports, shown
from pin_support import fingerprints
from publication_support import storage
from restore_install_scenes import plain
from restore_install_script import Accounts, Script, clock
from restore_install_support import ident
from restore_stage_fixtures import consistent

from compute_ops.core.recovery.assess_results import RecoveryPending, Stop
from compute_ops.core.recovery.install_ports import InstallPorts, RestoreInput
from compute_ops.core.recovery.install_published import InstalledDisposalPending
from compute_ops.core.recovery.restore_results import Restored, exit_status
from compute_ops.core.recovery.restore_run import restore_state
from compute_ops.core.recovery.resume_run import resume_recovery
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.layout_entries import RECEIPT

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.recovery.restore_results import RestoreResult
    from compute_ops.core.state.filesystem import Filesystem


def _restore(tmp_path: Path, fs: Filesystem) -> RestoreResult:
    fx = consistent(tmp_path)
    root = tmp_path / "state"
    asked = RestoreInput(
        root=root,
        source=fx.backup,
        scratch=fx.scratch,
        storage=storage(tmp_path, fs),
    )
    install = InstallPorts(
        confirm=Script(root), accounts=Accounts(), pins=fingerprints, clock=clock()
    )
    return restore_state(asked, install, ports(Operator(root), shown()))


def test_unfinished_disposal_stays_pending_on_resume(tmp_path: Path) -> None:
    plain(tmp_path)
    root = tmp_path / "state"
    native = native_filesystem()

    def fail(fd: int) -> None:
        switched = b" switched " in (root / RECEIPT).read_bytes()
        if switched and not os.path.samestat(root.stat(), os.fstat(fd)):
            raise OSError(errno.EIO, "cannot synchronize disposal")
        native.sync_directory(fd)

    result = _restore(tmp_path, replace(native, sync_directory=fail))
    assert isinstance(result, Restored)
    assert isinstance(result.install, InstalledDisposalPending)
    assert exit_status(result) == 5
    witness, stage = (root / RECEIPT).read_bytes(), result.install.stage
    installed = result.install.staged.evidence.stamp.installation_id
    script = shown()
    resumed = resume_recovery(root, ports(Operator(root), script))
    assert isinstance(resumed, RecoveryPending)
    assert (resumed.stop, resumed.exit_status) == (Stop.DISPOSAL_PENDING, 5)
    assert installed in resumed.reason
    assert str(stage) in resumed.reason
    assert script.calls == []
    assert (root / RECEIPT).read_bytes() == witness
    assert stage.exists()
    assert ident(root) == installed
