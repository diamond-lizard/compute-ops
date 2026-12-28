#!/usr/bin/env python3
# Imported by compute_ops.cli.blacklist while Click parses the command line.
"""Refuse machine numbers or a reason that cannot be stored, before any I/O."""

from pathlib import Path
from typing import TYPE_CHECKING

import click

if TYPE_CHECKING:
    from compute_ops.core.state.machine_ids import MachineIds


def _parsed(value: str, *, adding: bool) -> MachineIds:
    """Read the numbers; an add also limits how many there may be."""
    from compute_ops.core.state.machine_ids import MachineIds  # noqa: PLC0415

    machine_ids = MachineIds.parse(value)
    if adding:
        machine_ids.require_addable()
    return machine_ids


class MachineList(click.ParamType["MachineIds"]):
    """Machine numbers and ranges of them; ``adding`` limits how many."""

    name = "machine_ids"

    def __init__(self, *, adding: bool = False) -> None:
        """Remember whether the numbers are to be added."""
        self.adding = adding

    def convert(
        self, value: str, param: click.Parameter | None, ctx: click.Context | None
    ) -> MachineIds:
        """Return the numbers, or fail as a usage error."""
        try:
            return _parsed(value, adding=self.adding)
        except ValueError as error:
            self.fail(str(error), param, ctx)


class ReasonText(click.ParamType[str]):
    """Text with something other than blank space in it."""

    name = "text"

    def convert(
        self, value: str, param: click.Parameter | None, ctx: click.Context | None
    ) -> str:
        """Return the text unchanged, or fail as a usage error."""
        if not value.strip():
            self.fail("the reason cannot be blank", param, ctx)
        return value


def machine_params(*, adding: bool = False) -> list[click.Parameter]:
    """Declare the provider and the machine numbers of one command."""
    return [
        click.Option(["--provider"], required=True, help="Provider of the machines."),
        click.Argument(["machine_ids"], type=MachineList(adding=adding)),
    ]


def config_option() -> click.Option:
    """Declare the settings file override."""
    return click.Option(
        ["--config-file"],
        type=click.Path(path_type=Path, dir_okay=False),
        help="Use this configuration file.",
    )
