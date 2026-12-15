#!/usr/bin/env python3
# Deny one real SQLite operation during disposable publication verification.
"""Keep grant checks, real transactions and connection cleanup in the fault path."""

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from publication_support import candidate

from vast_engine.state.database import snapshot
from vast_engine.state.installation_guard import installation_guard
from vast_engine.state.locks import writer
from vast_engine.state.publication_switch import commit_stage

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from vast_engine.state.database import SnapshotReader
    from vast_engine.state.installation import Installation
    from vast_engine.state.publication_context import Storage
    from vast_engine.state.transactions import Stamp


@dataclass(slots=True)
class Denial:
    """Use SQLite's authorizer only on the selected verification snapshot."""

    operation: int
    target: str
    staged: bool = False
    refused: bool = False

    def authorize(
        self,
        action: int,
        name: str | None,
        _column: str | None,
        _database: str | None,
        _source: str | None,
    ) -> int:
        """Refuse one statement and let SQLite roll back normally."""
        if action == self.operation and name == self.target:
            self.refused = True
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    @contextmanager
    def read(self, grant: Installation) -> Iterator[sqlite3.Connection]:
        """Distinguish private stage verification from the active reopen."""
        staged = grant.path.parent.name.startswith("stage-")
        with snapshot(grant) as db:
            self._restrict(db, staged=staged)
            yield db

    def _restrict(self, db: sqlite3.Connection, *, staged: bool) -> None:
        if staged == self.staged:
            db.set_authorizer(self.authorize)


def publish(root: Path, first: Stamp, media: Storage, read: SnapshotReader) -> None:
    """Inject only after preparing the independent expected evidence."""
    with writer(root) as owner, installation_guard(root, exclusive=owner) as guard:
        job = media.checked(guard)
        stage, facts = candidate(job, first)
        commit_stage(replace(job, incoming_snapshot=read), stage, facts)
