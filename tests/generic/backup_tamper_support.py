#!/usr/bin/env python3
# Spoil a real backup copy so that verification must refuse it, with make pytest.
"""Each change leaves a readable database which differs from its captured source."""

from typing import TYPE_CHECKING

from compute_ops.core.state.schema import SCHEMA_VERSION

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Callable
    from typing import Final

type Tamper = Callable[[sqlite3.Connection], None]

_BINDING_GUARD: Final = "immutable_binding"


def advance_revision(db: sqlite3.Connection) -> None:
    """Give the copy another revision of the same installation."""
    db.execute("UPDATE installation SET revision = revision + 1")


def other_installation(db: sqlite3.Connection) -> None:
    """Give the copy the identity of a different installation."""
    db.execute(
        "UPDATE installation SET installation_id = 'aaaaaaaaaaaa4aaa8aaaaaaaaaaaaaaa'"
    )


def newer_schema(db: sqlite3.Connection) -> None:
    """Declare a schema which this release does not know."""
    db.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")


def other_binding(db: sqlite3.Connection) -> None:
    """Rebind the copy to another account, keeping its catalog unchanged."""
    (guard,) = db.execute(
        "SELECT sql FROM sqlite_schema WHERE name = ?", (_BINDING_GUARD,)
    ).fetchone()
    db.execute(f"DROP TRIGGER {_BINDING_GUARD}")
    db.execute("UPDATE binding SET account_id = 'another-account'")
    db.execute(guard)


def broken_reference(db: sqlite3.Connection) -> None:
    """Add a row which names a restoration and an account that do not exist.

    The connection must not enforce foreign keys at this statement.
    """
    db.execute("PRAGMA defer_foreign_keys = ON")
    db.execute("INSERT INTO account_change VALUES ('none', 'vast', 'old', 'new', 1)")


REFUSALS: Final[tuple[tuple[Tamper, str], ...]] = (
    (advance_revision, "stale or from another installation"),
    (other_installation, "stale or from another installation"),
    (newer_schema, "Newer state schema"),
    (other_binding, "differs from its source at capture"),
    (broken_reference, "Broken state references"),
)
