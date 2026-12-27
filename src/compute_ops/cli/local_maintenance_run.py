#!/usr/bin/env python3
# Imported by compute_ops.cli.local_maintenance once arguments have been parsed.
"""Run local state maintenance; only the state directory is configured."""

import sqlite3
from contextlib import contextmanager
from functools import partial
from typing import TYPE_CHECKING

import click

from compute_ops.cli.local_maintenance_consent import confirm_migration
from compute_ops.cli.local_maintenance_host import live_host
from compute_ops.config.location import config_path
from compute_ops.config.resolve import load_inputs
from compute_ops.config.state_inputs import resolve_state
from compute_ops.config.state_selection import StateOperation, StateRequest
from compute_ops.core.config_errors import ConfigError
from compute_ops.core.state.state_root import real_root
from compute_ops.maintenance import backup_state
from compute_ops.types import StateError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from compute_ops.cli.local_maintenance_host import Host
    from compute_ops.maintenance import MigrationResult


@contextmanager
def _refusals() -> Iterator[None]:
    """Report configuration, state and storage refusals as exit 1."""
    try:
        yield
    except (ConfigError, StateError, OSError) as error:
        raise click.ClickException(str(error)) from None
    except sqlite3.Error as error:
        message = f"State database operation failed: {error}"
        raise click.ClickException(message) from None


def _state_dir(host: Host, config_file: Path | None, op: StateOperation) -> Path:
    path = config_path(host.env, selected=config_file)
    found = resolve_state(load_inputs(path, {}), StateRequest(op))
    return real_root(found.state_dir)


def run_backup(
    make_host: Callable[[], Host] | None,
    config_file: Path | None,
    to: Path | None,
) -> None:
    """Capture one backup, print its path and warn of pin discrepancies."""
    with _refusals():
        host = (make_host or live_host)()
        root = _state_dir(host, config_file, StateOperation.BACKUP)
        result = backup_state(root, host.reader, to)
    for found in result.manifest.discrepancies:
        warning = (
            f"Warning: pin discrepancy in slot {found.slot}: {found.kind}; "
            "kept in the backup as found, not trusted."
        )
        click.echo(warning, err=True)
    click.echo(f"Backup created: {result.path}")


def run_migrate(make_host: Callable[[], Host] | None, config_file: Path | None) -> None:
    """Upgrade with consent and report the outcome; a decline exits 1."""
    with _refusals():
        host = (make_host or live_host)()
        root = _state_dir(host, config_file, StateOperation.MIGRATE)
        confirm = partial(confirm_migration, host.confirmation)
        result = host.migrate(root, confirm, host.reader)
    _report(root, result)


def _report(root: Path, result: MigrationResult) -> None:
    if result.outcome == "declined":
        message = "Migration declined; nothing was changed."
        raise click.ClickException(message)
    if result.outcome == "absent":
        click.echo(f"No installation at {root}; nothing to migrate.")
    elif result.outcome == "current":
        click.echo(f"State at {root} is already current; nothing was changed.")
    else:
        click.echo(f"Migrated state at {root}. Verified backup: {result.backup}")
