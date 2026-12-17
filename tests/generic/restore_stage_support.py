#!/usr/bin/env python3
# Run restore staging against disposable destinations with make pytest.
"""A real guarded destination root, a real backup and a real staging attempt."""

import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from pin_support import fingerprints
from publication_support import storage
from state_support import ACCOUNT

from vast_engine.state.installation_files import DATABASE
from vast_engine.state.installation_guard import installation_guard
from vast_engine.state.locks import writer
from vast_engine.state.publication_context import Destination
from vast_engine.state.recovery import RestoreReceipt
from vast_engine.state.restore_stage import (
    RestoreRequest,
    StagedRestore,
    stage_restore,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from restore_verify_support import Fixture

    from vast_engine.state.bindings import VerifiedAccount
    from vast_engine.state.pin_files import Reader
    from vast_engine.state.publication_io import Publication

RECEIPT = RestoreReceipt("snapshot", 100)


@contextmanager
def destination(tmp_path: Path) -> Iterator[Publication]:
    """Hold the writer and guard of a destination root, new or installed."""
    root = tmp_path / "dest"
    with (
        writer(root, create=True) as owner,
        installation_guard(root, exclusive=owner, prepare=True) as guard,
    ):
        yield storage(tmp_path).checked(guard)


def stage(
    job: Publication,
    fx: Fixture,
    outgoing: Destination | None = None,
    proof: VerifiedAccount = ACCOUNT,
    reader: Reader = fingerprints,
) -> StagedRestore:
    """Stage the fixture's backup, by default into an absent destination."""
    where = Destination(None, None, None) if outgoing is None else outgoing
    request = RestoreRequest(proof, RECEIPT, where, reader)
    return stage_restore(job, fx.backup, fx.scratch, request)


def stage_dir(root: Path) -> list[Path]:
    """List the staging siblings that exist beside the active name."""
    return sorted(root.glob("stage-*"))


def query(root: Path, staged: StagedRestore, sql: str) -> list[tuple[object, ...]]:
    """Read the staged database through an independent read-only connection."""
    uri = (root / staged.stage.name / DATABASE).as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        return db.execute(sql).fetchall()


@dataclass(frozen=True, slots=True)
class Tampering(Destination):
    """Plant a foreign entry in the stage during the final recheck, then fail."""

    def verify(self, job: Publication, token: str | None) -> None:
        """Behave normally until a stage exists, then make its ownership doubtful."""
        if token is None:
            Destination.verify(self, job, token)
            return
        (job.guard.root / f"stage-{token}" / "intruder").write_bytes(b"x")
        message = "destination changed"
        raise RuntimeError(message)
