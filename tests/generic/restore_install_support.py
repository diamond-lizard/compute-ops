#!/usr/bin/env python3
# Run one real restoration against disposable state and read its gate back.
"""Overrides are explicit; the defaults are the real writer and local storage."""

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from typing import TYPE_CHECKING

from pin_support import fingerprints
from publication_support import storage
from restore_install_script import Accounts, clock

from compute_ops.core.recovery.install_ports import InstallPorts, RestoreInput
from compute_ops.core.recovery.install_run import install_snapshot
from compute_ops.core.state.installation_files import DATABASE

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from restore_install_script import Script
    from restore_verify_support import Fixture

    from compute_ops.core.recovery.install_results import InstallResult
    from compute_ops.core.state.publication_context import Storage


@dataclass(frozen=True, slots=True, kw_only=True)
class Setup:
    """Optional overrides of one restoration call."""

    accounts: Accounts | None = None
    root: Path | None = None
    media: Storage | None = None
    source: Path | None = None
    now: Callable[[], int] | None = None


def run(
    tmp_path: Path, fx: Fixture, script: Script, setup: Setup | None = None
) -> InstallResult:
    """Restore the fixture's backup into ``tmp_path / "state"``."""
    use = Setup() if setup is None else setup
    asked = RestoreInput(
        root=tmp_path / "state" if use.root is None else use.root,
        source=fx.backup if use.source is None else use.source,
        scratch=fx.scratch,
        storage=storage(tmp_path) if use.media is None else use.media,
    )
    ports = InstallPorts(
        confirm=script,
        accounts=Accounts() if use.accounts is None else use.accounts,
        pins=fingerprints,
        clock=clock() if use.now is None else use.now,
    )
    return install_snapshot(asked, ports)


def read_rows(root: Path, sql: str) -> list[tuple[object, ...]]:
    uri = (root / "active" / DATABASE).as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        return db.execute(sql).fetchall()


def gate(root: Path) -> list[tuple[object, ...]]:
    """Read the recovery gate of the active tree independently."""
    sql = "SELECT snapshot_id, installed_at, inspection_gap, progress_loss_ack_at"
    return read_rows(root, sql + " FROM pending_recovery")


def ident(root: Path) -> str:
    """Read the active installation identity independently."""
    return str(read_rows(root, "SELECT installation_id FROM installation")[0][0])
