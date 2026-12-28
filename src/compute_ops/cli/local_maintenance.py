#!/usr/bin/env python3
# Registered by the command group; run as `compute-ops backup-state --help`.
"""Declare the local state commands without loading the library."""

from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

import click

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.cli.local_maintenance_host import Host

_BACKUP_HELP = """Create a verified local snapshot of the state and print its path.

The backup holds the database and host-key pin files, not the configuration,
keys or credentials. Only state_dir is read from the configuration. No provider
is contacted and the live state records are not modified. An existing
destination is never overwritten. Without --to, a new name is chosen under
backups/ in the state directory. Pin discrepancies are kept and warned about.

\b
Exit codes: 0 success, 1 refused or failed, 2 invalid usage.
"""

_MIGRATE_HELP = """Upgrade the local state schema after a verified backup.

This release has no upgrade to apply. Missing or current state is reported and
left as it is. State with an older or newer schema is refused unchanged.

This release cannot upgrade older state. Keep using the release that wrote it,
or first check on the provider's website that nothing recorded there still
exists or bills, and then use a new state directory. For newer state, use a
newer release.

Only state_dir is read from the configuration. No provider is contacted.

\b
Exit codes: 0 success or nothing to do, 1 refused, declined or failed,
2 invalid usage.
"""


def _config_option() -> click.Option:
    return click.Option(
        ["--config-file"],
        type=click.Path(path_type=Path, dir_okay=False),
        help="Use this configuration file.",
    )


def _backup(
    host: Callable[[], Host] | None,
    /,
    to: Path | None,
    config_file: Path | None,
) -> None:
    # Parsing and --help must not pay for, or depend on, the library.
    from compute_ops.cli.local_maintenance_run import run_backup  # noqa: PLC0415

    run_backup(host, config_file, to)


def _migrate(host: Callable[[], Host] | None, /, config_file: Path | None) -> None:
    from compute_ops.cli.local_maintenance_run import run_migrate  # noqa: PLC0415

    run_migrate(host, config_file)


def backup_state_command(host: Callable[[], Host] | None = None) -> click.Command:
    """Build the command; ``host`` supplies the environment and local tools."""
    destination = click.Option(
        ["--to"],
        type=click.Path(path_type=Path, readable=False),
        help="Create the backup at this new path.",
    )
    return click.Command(
        "backup-state",
        params=[destination, _config_option()],
        callback=partial(_backup, host),
        help=_BACKUP_HELP,
    )


def migrate_state_command(host: Callable[[], Host] | None = None) -> click.Command:
    """Build the command; ``host`` also supplies how consent is asked."""
    return click.Command(
        "migrate-state",
        params=[_config_option()],
        callback=partial(_migrate, host),
        help=_MIGRATE_HELP,
    )


backup_state = backup_state_command()
migrate_state = migrate_state_command()
