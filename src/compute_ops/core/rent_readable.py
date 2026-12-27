#!/usr/bin/env python3
# Imported by rent_stop before it names a command which reads a rental attempt.
"""Read only; no account is proven and nothing is asked."""

import sqlite3
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.release_line import release_line
from compute_ops.core.sqlite_failures import system_failure
from compute_ops.core.state.attempt_operation import operation_of
from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.damaged_record import (
    DamagedRecordError,
    UnreadableRecordError,
)
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state_access import StateAccess


@dataclass(frozen=True, slots=True)
class Unread:
    """What a failed read of an attempt said, and why no command is named."""

    error: Exception
    damaged: bool

    @property
    def why(self) -> str:
        """Say what compute-ops cannot do with the attempt."""
        if self.damaged:
            return "compute-ops cannot release it because its record is damaged."
        return "compute-ops could not read its record, so it names no release command."


def _read(db: sqlite3.Connection, attempt_id: str) -> None:
    record = f"The saved record of rental attempt {attempt_id}"
    try:
        query = "SELECT 1 FROM attempt WHERE attempt_id = ?"
        if db.execute(query, (attempt_id,)).fetchone() is None:
            message = f"{record} is missing"
            raise DamagedRecordError(message)
        operation_of(db, read_attempt(db, attempt_id))
    except (ValueError, TypeError) as error:
        message = f"{record} cannot be read"
        raise UnreadableRecordError(message) from error
    except sqlite3.OperationalError as error:
        if system_failure(error):
            raise
        message = f"{record} cannot be read"
        raise UnreadableRecordError(message) from error


def require_readable(root: Path, attempt_id: str) -> None:
    """Refuse an attempt whose records no command could act on.

    A missing, undecodable or invalid value raises ``DamagedRecordError``;
    other failures, such as a state which cannot be opened, propagate.
    """
    with installation(root) as tree, snapshot(tree) as db:
        _read(db, attempt_id)


def read_failure(root: Path, attempt_id: str) -> Unread | None:
    """Read the attempt as a command would; return what stopped that, if anything."""
    try:
        require_readable(root, attempt_id)
    except DamagedRecordError as error:
        return Unread(error, damaged=True)
    except (StateError, sqlite3.Error, OSError) as error:
        return Unread(error, damaged=False)
    except Exception as error:  # noqa: BLE001 - a report must survive any failure
        message = f"unexpected error in the program ({type(error).__name__})"
        return Unread(StateError(message), damaged=False)
    return None


def volume_line(access: StateAccess, attempt_id: str) -> str:
    """Name the release command of a volume only where it could read the attempt."""
    failed = read_failure(access.root, attempt_id)
    if failed is None:
        name = access.tool.command_name
        return release_line(attempt_id, ResourceKind.VOLUME, name)
    return (
        f"{failed.error}. For rental attempt {attempt_id}: {failed.why} Check the "
        "Vast console for its volume."
    )
