#!/usr/bin/env python3
# Run restore staging against disposable destinations with make pytest.
"""A real writer, real guards on a destination root, a real backup and staging."""

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from typing import TYPE_CHECKING

from pin_support import fingerprints
from state_support import ACCOUNT

from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.publication_context import Destination
from compute_ops.core.state.recovery import RestoreReceipt
from compute_ops.core.state.restore_stage import (
    RestoreRequest,
    StagedRestore,
    stage_restore,
)

if TYPE_CHECKING:
    from pathlib import Path

    from restore_stage_site import Site
    from restore_verify_support import Fixture

    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state.publication_io import Publication
    from compute_ops.providers.base.verified_account import VerifiedAccount

RECEIPT = RestoreReceipt("snapshot", 100)


def request(
    outgoing: Destination | None = None,
    proof: VerifiedAccount = ACCOUNT,
    reader: Reader = fingerprints,
) -> RestoreRequest:
    """Build a request, by default into an absent destination."""
    where = Destination(None, None, None) if outgoing is None else outgoing
    return RestoreRequest(proof, RECEIPT, where, reader)


def stage(
    site: Site,
    fx: Fixture,
    outgoing: Destination | None = None,
    proof: VerifiedAccount = ACCOUNT,
    reader: Reader = fingerprints,
) -> StagedRestore:
    """Stage the fixture's backup, by default into an absent destination."""
    asked = request(outgoing, proof, reader)
    return stage_restore(site.owner, site.storage, fx.backup, fx.scratch, asked)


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
