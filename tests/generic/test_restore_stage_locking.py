#!/usr/bin/env python3
# Prove restore staging holds no installation guard while the local reader runs.
"""Real locks and a real active installation; changed private bytes never staged."""

import fcntl
import threading
from typing import TYPE_CHECKING

from installation_support import install
from pin_support import fingerprints
from restore_stage_fixtures import active_state, consistent
from restore_stage_site import destination, installed
from restore_stage_support import stage, stage_dir

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import guarded_installation
from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.layout_entries import GUARD
from compute_ops.core.state.transactions import stamp
from compute_ops.core.state.tree_access import classify

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.transactions import Stamp

JOIN = 30  # a failure bound only; a passing run never waits for it


def _status(root: Path) -> Stamp:
    """Take a shared guard and read the installation as a status read would."""
    with installation_guard(root) as guard:
        classify(guard)
        with guarded_installation(guard) as live, snapshot(live) as db:
            return stamp(db)


def _read_active(root: Path, found: list[Stamp | BaseException]) -> None:
    try:
        found.append(_status(root))
    except BaseException as error:  # noqa: BLE001
        found.append(error)


def _exclusive_free(root: Path) -> bool:
    """Whether a new open description can take the exclusive guard right now."""
    with (root / GUARD).open("rb") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        return True


def test_local_reader_runs_while_status_reads_the_active_installation(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "dest"
    first = install(root)
    before = active_state(root, tmp_path / "before")
    found: list[Stamp | BaseException] = []
    free: list[bool] = []
    staged_now: list[list[Path]] = []

    def reader(path: Path) -> tuple[str, ...]:
        free.append(_exclusive_free(root))
        staged_now.append(stage_dir(root))
        worker = threading.Thread(target=_read_active, args=(root, found))
        worker.start()
        worker.join(JOIN)
        assert not worker.is_alive()
        return fingerprints(path)

    with destination(tmp_path) as site:
        staged = stage(site, fx, installed(site, first), reader=reader)
    assert free == [True]
    assert staged_now == [[]]
    (read,) = found
    assert not isinstance(read, BaseException), read
    assert read.installation_id == first.installation_id
    assert active_state(root, tmp_path / "after") == before
    assert stage_dir(root) == [root / staged.stage.name]
