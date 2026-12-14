#!/usr/bin/env python3
# Open scoped SQLite handles under the caller's installation guard.
"""Use WAL without fallback and require ownership for writable connections."""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path
from typing import Final, Protocol

from vast_engine.state.database_identity import require_private_file
from vast_engine.state.installation import Installation
from vast_engine.state.installation_files import DATABASE
from vast_engine.state.schema import StateError
from vast_engine.state.sqlite_policy import configure
from vast_engine.state.sqlite_scope import StateConnection
from vast_engine.state.write_slot import WriteSlot

_MINIMUM_SQLITE: Final = (3, 37, 0)
# Concurrent first opens can contend while SQLite rebuilds its shared WAL index.
_WAL_OPEN_SECONDS: Final = 0.25


class Writer(Protocol):
    """Evidence of the outer writer lock, owned through connection close."""

    def require_writer(self, path: Path) -> WriteSlot:
        """Raise if this owner does not hold write authority for this database."""
        ...


def _open(path: Path, mode: str) -> StateConnection:
    """Escape the entire filename before adding a non-creating URI mode."""
    uri = f"{path.absolute().as_uri()}?mode={mode}"
    try:
        return sqlite3.connect(
            uri,
            uri=True,
            factory=StateConnection,
            autocommit=True,
            timeout=_WAL_OPEN_SECONDS,
        )
    except sqlite3.Error as error:
        message = f"Cannot open {path}; check access or restore the missing database"
        raise StateError(message) from error


def _source(
    source: Path | Installation, owner: Writer | None
) -> tuple[Path, str | None]:
    if isinstance(source, Installation):
        path = source.path
        if owner is not None and owner is not source:
            message = "Cannot combine installation grants"
            raise StateError(message)
        return path, source.installation_id
    if isinstance(owner, Installation):
        return source, owner.installation_id
    if source.name.casefold() == DATABASE:
        message = "Managed database access requires a guarded installation"
        raise StateError(message)
    require_private_file(source)
    return source, None


@contextmanager
def connection(
    source: Path | Installation,
    owner: Writer | None = None,
    *,
    create: bool = False,
) -> Iterator[sqlite3.Connection]:
    """Open existing state, or exclusively reserve a new private staging file."""
    if sqlite3.sqlite_version_info < _MINIMUM_SQLITE:
        message = "Use SQLite 3.37 or later for strict state tables"
        raise StateError(message)
    path, expected = _source(source, owner)
    if create and (owner is None or expected is not None):
        message = "Cannot initialize state without a private staging writer"
        raise StateError(message)
    with ExitStack() as stack:
        if owner is not None:
            stack.enter_context(owner.require_writer(path))
        if create:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        db = _open(path, "ro" if owner is None else "rw")
        stack.callback(db.close)
        try:
            db.installation_id = expected
            configure(db, create=create, writable=owner is not None)
            # Never carry the startup allowance into a transaction or checkpoint.
            db.execute("PRAGMA busy_timeout = 0")
        except sqlite3.Error as error:
            message = f"Cannot configure {path}; check WAL access, locks and integrity"
            raise StateError(message) from error
        yield db
