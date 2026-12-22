#!/usr/bin/env python3
# The `init-config` command: write a new configuration and say where it is.
"""Create the operator's config file; never read or replace an existing one."""

import os
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

import click

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    type Generate = Callable[[Mapping[str, str], Path | None], Path]

_HELP = """Create a new configuration file and print its path.

An existing file is never read or overwritten. Replace the CHANGE_ME values
you need before using other commands.
"""


def _generate(env: Mapping[str, str], selected: Path | None) -> Path:
    """Write the generated file at the selected or XDG location."""
    from compute_ops.config.generation import generate_config  # noqa: PLC0415

    return generate_config(env, selected=selected)


def _create(generate: Generate, config_file: Path | None) -> None:
    """Create the file and print its path; a refusal or I/O failure exits 1."""
    try:
        created = generate(os.environ, config_file)
    except OSError as error:
        raise click.ClickException(str(error)) from None
    click.echo(f"Created configuration file: {created.absolute()}")


def init_config_command(generate: Generate = _generate) -> click.Command:
    """Build the command around the callable that writes the file."""
    destination = click.Option(
        ["--config-file"],
        type=click.Path(path_type=Path, readable=False),
        help="Create this file instead of the one at the standard XDG location.",
    )
    return click.Command(
        "init-config",
        callback=partial(_create, generate),
        params=[destination],
        help=_HELP,
    )


init_config = init_config_command()
