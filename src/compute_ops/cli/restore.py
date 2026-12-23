#!/usr/bin/env python3
# Registered by the command group; run as `compute-ops restore-state --help`.
"""Declare restoration and its one required selector without loading the library."""

from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

import click

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.cli.restore_host import RestoreHost

_HELP = """Install a backup over local state, or reassess a pending restoration.

Give exactly one of --from PATH or --resume. Only state_dir and provider access
are read from the configuration. Nothing at a provider is changed.

--from replaces only the active state tree, after confirmation at a terminal;
backups and other entries are kept. There is no advance consent. Replacing the
state does not undo provider actions. A backup also restores its saved host
keys, so use only backups you trust. --resume never installs anything.

A Vast volume listing cannot show that nothing is missing, so a restoration
stays in recovery. A backup of another account than the current state's is
refused unless your API key proves to belong to it and you confirm the change.
With no current state, or when it is lost or its account cannot be read, the
backup's account is not checked before it is installed.

\b
Exit codes: 0 recovery complete, 1 refused or failed before installation or
nothing to resume, 2 invalid usage, 5 installed but recovery still active.
"""


def _invoke(
    host: Callable[[], RestoreHost] | None,
    /,
    sources: tuple[Path, ...],
    resume: int,
    config_file: Path | None,
) -> None:
    if len(sources) + resume != 1:
        message = "Give exactly one of --from PATH or --resume, once."
        raise click.UsageError(message)
    # Parsing and --help must not pay for, or depend on, the library.
    from compute_ops.cli.restore_run import run_restore  # noqa: PLC0415

    source = sources[0] if sources else None
    raise click.exceptions.Exit(run_restore(host, source, config_file))


def restore_state_command(
    host: Callable[[], RestoreHost] | None = None,
) -> click.Command:
    """Build the command; ``host`` supplies providers, the terminal and tools."""
    path = click.Path(path_type=Path, readable=False)
    params: list[click.Parameter] = [
        click.Option(
            ["--from", "sources"],
            multiple=True,
            type=path,
            help="Install the backup at this path.",
        ),
        click.Option(
            ["--resume"], count=True, help="Reassess the installed restoration."
        ),
        click.Option(
            ["--config-file"],
            type=click.Path(path_type=Path, dir_okay=False),
            help="Use this configuration file.",
        ),
    ]
    callback = partial(_invoke, host)
    return click.Command("restore-state", params=params, callback=callback, help=_HELP)


restore_state = restore_state_command()
