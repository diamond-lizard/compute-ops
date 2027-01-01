#!/usr/bin/env python3
# Imported by compute_ops.cli.rent_run to end a report which names next steps.
"""Each sentence is added once to the whole report, never once per resource."""

import shlex
from contextlib import contextmanager
from typing import TYPE_CHECKING, Final

import click

from compute_ops.cli.commands import COMMANDS
from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

_COMMAND: Final = DEFAULT_TOOL_IDENTITY.command_name
RECONCILE: Final = (
    f"`{_COMMAND} reconcile` shows where the local records and the account "
    "differ; it changes nothing."
)
# A report with any of these sends the operator to look for, or remove, something.
_MAY_BILL: Final = (
    "Vast console",
    "provider's console",
    f"{_COMMAND} destroy-",
    f"{_COMMAND} status",
    "may still",
    "may be billing",
    "may exist",
    "may bill",
)


def resolved_config(config_file: Path | None) -> Path | None:
    """Make the path absolute, or refuse where the working directory is gone."""
    if config_file is None:
        return None
    try:
        return config_file.absolute()
    except OSError as error:
        argument = line_safe(str(config_file))
        message = (
            f"Cannot resolve the --config-file path {argument}: {error}. "
            "Nothing was rented"
        )
        raise click.ClickException(message) from None


def config_line(report: str, config_file: Path | None) -> list[str]:
    """Name the argument to repeat, if one was given and the report has commands."""
    if config_file is None:
        return []
    if not any(f"{_COMMAND} {name}" in report for name in COMMANDS):
        return []
    argument = line_safe(shlex.quote(str(config_file.absolute())))
    said = f"Use `--config-file {argument}` with every {_COMMAND} command named here"
    return [f"{said}, as for this run."]


def _missing(report: str, config_file: Path | None) -> list[str]:
    """Return the lines which a failure report lacks."""
    lines = []
    if f"{_COMMAND} reconcile" not in report:
        lines += [RECONCILE] if any(sign in report for sign in _MAY_BILL) else []
    return lines + config_line("\n".join([report, *lines]), config_file)


def _note(error: BaseException, shown: list[str], config_file: Path | None) -> None:
    """Add the missing lines to an error or interrupt which already has notes."""
    if notes := getattr(error, "__notes__", ()):
        for line in _missing("\n".join([*shown, *notes]), config_file):
            error.add_note(line)


@contextmanager
def closing_failures(config_file: Path | None) -> Iterator[list[str]]:
    """Complete a refusal's message, or the notes of an error or interrupt.

    The caller adds to the yielded list each report which it printed earlier;
    their commands count as named here. A usage error is left as it is: it keeps
    its exit status and advises nothing.
    """
    shown: list[str] = []
    try:
        yield shown
    except click.UsageError:
        raise
    except click.ClickException as refusal:
        if not (lines := _missing("\n".join([*shown, refusal.message]), config_file)):
            raise
        message = "\n".join([refusal.message, *lines])
        raise click.ClickException(message) from None
    except (Exception, KeyboardInterrupt) as error:
        _note(error, shown, config_file)
        raise
