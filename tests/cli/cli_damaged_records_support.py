#!/usr/bin/env python3
# Imported by the damaged record CLI tests: damage rows and check the refusal.
"""A refusal exits plainly, sends no DELETE and leaves every table as it was."""

from typing import TYPE_CHECKING

from cli_resource_action_destroy_support import sent
from restore_preflight_support import active_database, damage
from state_fixtures import viewed

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    import click
    from cli_resource_action_support import Desk

    from compute_ops.cli.resource_action_host import ResourceHost

    type Build = Callable[[Callable[[], ResourceHost]], click.Command]


def damaged(root: Path, sql: str) -> None:
    """Damage the installation's database with one statement."""
    damage(active_database(root), sql)


def value(root: Path, sql: str) -> str:
    """Read one stored text."""
    with viewed(root) as db:
        return str(db.execute(sql).fetchone()[0])


def tables(root: Path) -> dict[str, list[str]]:
    """Return the content of every table."""
    with viewed(root) as db:
        query = "SELECT name FROM sqlite_schema WHERE type = 'table'"
        return {
            name: sorted(
                repr(tuple(row))
                for row in db.execute(f"SELECT * FROM {name}")  # noqa: S608
            )
            for (name,) in db.execute(query).fetchall()
        }


def refusal(at: Desk, build: Build, *args: str) -> str:
    """Run a command which must refuse and change nothing; return what it said."""
    before = tables(at.root)
    done = at.invoke(build, *args)
    assert done.exit_code == 1, (done.stderr, done.exception)
    assert isinstance(done.exception, SystemExit)
    assert sent(at) == []
    assert tables(at.root) == before
    return done.stderr
