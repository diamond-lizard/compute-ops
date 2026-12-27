#!/usr/bin/env python3
# Registered by the command group; run as `compute-ops setup-check --help`.
"""Declare the read-only setup checks without loading the library."""

from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

import click

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.cli.marketplace import Host

_HELP = """Check the configuration, SSH key, state directory and every configured
provider.

All problems are reported together. No records and no state directory are
created or changed. Exit 1 means at least one check failed or could not be
attempted.

The account owner check passes only for a personal Vast account; team keys are
refused.
"""


def _invoke(host: Callable[[], Host] | None, /, *, config_file: Path | None) -> None:
    # Parsing and --help must not pay for, or depend on, the library.
    from compute_ops.cli.setup_run import run_setup_check  # noqa: PLC0415

    text, code = run_setup_check(host, config_file)
    click.echo(text)
    raise click.exceptions.Exit(code)


def setup_check_command(host: Callable[[], Host] | None = None) -> click.Command:
    """Build the command; ``host`` supplies environment and provider access."""
    config = click.Option(
        ["--config-file"],
        type=click.Path(path_type=Path, dir_okay=False),
        help="Use this configuration file.",
    )
    return click.Command(
        "setup-check", params=[config], callback=partial(_invoke, host), help=_HELP
    )


setup_check = setup_check_command()
