#!/usr/bin/env python3
# Back up a disposable site and restore a backup over it.
"""Real backups and installation; only the operator's answers are scripted."""

from typing import TYPE_CHECKING

from pin_support import fingerprints
from publication_support import storage
from restore_install_script import Accounts, Script, clock

from compute_ops.core.recovery.install_ports import InstallPorts, RestoreInput
from compute_ops.core.recovery.install_run import install_snapshot
from compute_ops.core.state.backup import backup_state

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.core.recovery.install_results import InstallResult


def backup(place: Site) -> Path:
    """Take a verified backup of the site's current state."""
    return backup_state(place.bound.root, fingerprints).path


def restore_over(
    parent: Path, place: Site, source: Path, script: Script | None = None
) -> InstallResult:
    """Restore ``source`` over the site, answering yes to every question."""
    scratch = parent / "scratch"
    scratch.mkdir(mode=0o700, exist_ok=True)
    root = place.bound.root
    asked = RestoreInput(
        root=root, source=source, scratch=scratch, storage=storage(parent)
    )
    ports = InstallPorts(
        confirm=Script(root) if script is None else script,
        accounts=Accounts(),
        pins=fingerprints,
        clock=clock(),
    )
    return install_snapshot(asked, ports)
