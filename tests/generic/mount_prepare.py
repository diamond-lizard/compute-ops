#!/usr/bin/env python3
# Prepare disposable managed state for mount crossing regression cases.
"""Create only names that a case later covers with a real bind mount."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

from installation_support import install
from publication_support import storage
from switch_support import pause_after_switch

from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.operation_ids import lock_name
from compute_ops.core.state.publication_receipt import Phase
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

OPERATION = "0123456789ab4def8123456789abcdef"


def lock_file(root: Path) -> Path:
    """Name the idle operation lock created for liveness and retirement cases."""
    return root / "active" / "operations" / lock_name(OPERATION)


def prepare_lock(root: Path) -> None:
    """Create a private idle lock below the active operations directory."""
    lock_file(root).touch(mode=0o600)


def prepare_unrelated(root: Path) -> None:
    """Create a directory outside managed state for the false-positive control."""
    (root.parent / "unrelated").mkdir(mode=0o700)


def sidecar(suffix: str) -> Callable[[Path], None]:
    """Create an empty companion name, which active state permits."""

    def create(root: Path) -> None:
        (root / "active" / (DATABASE + suffix)).touch(mode=0o600)

    return create


def interrupted(root: Path) -> None:
    """Leave a switched exchange whose predecessor still awaits disposal."""
    first = inspect_installation(root).observed
    if first is None:
        message = "Expected an installation before interrupting disposal"
        raise StateError(message)
    pause_after_switch(root, first, storage(root.parent), phase=Phase.SWITCHED)


def _incoming(root: Path, mode: str) -> sqlite3.Connection:
    uri = f"{(root / 'active' / DATABASE).absolute().as_uri()}?mode={mode}"
    db = sqlite3.connect(uri, uri=True, autocommit=True)
    # Like the project's readers, leave the WAL and its index behind on close.
    db.setconfig(sqlite3.SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE)
    return db


def read_before_disposal(root: Path) -> None:
    """Interrupt disposal after a read-only read created an empty WAL and index."""
    interrupted(root)
    with closing(_incoming(root, "ro")) as db:
        db.execute("SELECT count(*) FROM sqlite_schema").fetchone()


def frames_before_disposal(root: Path) -> None:
    """Interrupt disposal with committed WAL frames that preserve logical state."""
    interrupted(root)
    with closing(_incoming(root, "rw")) as db:
        version = int(db.execute("PRAGMA user_version").fetchone()[0])
        db.execute(f"PRAGMA user_version = {version}")


def fixture(root: Path) -> None:
    """Publish one real installation with a pin before any case preparation."""
    install(root)
