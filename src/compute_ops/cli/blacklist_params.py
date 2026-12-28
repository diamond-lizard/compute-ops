#!/usr/bin/env python3
# Imported by compute_ops.cli.blacklist while Click parses the command line.
"""Refuse a machine number or reason that cannot be stored, before any I/O."""

from pathlib import Path

import click


class MachineNumber(click.ParamType[int]):
    """One positive whole number that SQLite can hold, written in digits."""

    name = "machine_id"

    def convert(
        self, value: str, param: click.Parameter | None, ctx: click.Context | None
    ) -> int:
        """Return the number, or fail as a usage error."""
        from compute_ops.core.state.schema import MAX_INTEGER  # noqa: PLC0415

        digits = value.isascii() and value.isdigit()
        number = int(value) if digits and len(value) <= len(str(MAX_INTEGER)) else 0
        if not 0 < number <= MAX_INTEGER:
            self.fail("expected one positive machine number", param, ctx)
        return number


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


def machine_params() -> list[click.Parameter]:
    """Declare the provider and machine number that name one machine."""
    return [
        click.Option(["--provider"], required=True, help="Provider of the machine."),
        click.Argument(["machine_id"], type=MachineNumber()),
    ]


def config_option() -> click.Option:
    """Declare the settings file override."""
    return click.Option(
        ["--config-file"],
        type=click.Path(path_type=Path, dir_okay=False),
        help="Use this configuration file.",
    )
