#!/usr/bin/env python3
# Registered by the command group; run as `compute-ops status|reconcile --help`.
"""Declare the two account reports without loading the library."""

from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, TypedDict

import click

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import NotRequired, Unpack

    from compute_ops.cli.report_host import ReportHost

    class _Flags(TypedDict):
        config_file: Path | None
        as_json: bool
        show_all: NotRequired[bool]
        charges: NotRequired[bool]


_STATUS_HELP = """Report live resources of every configured provider.

Nothing is changed. Exit 0 means the report is complete, even with issues;
exit 3 means an inventory, or requested billing, is incomplete.
Exit 1 means no report could be made.

Vast resources are listed only for a proven personal account. Volume listings
are incomplete, so the report normally exits 3.
"""
_RECONCILE_HELP = """Report where local records and provider inventories differ.

Nothing is repaired. Exit 0 means no issues, 4 means issues were found and
3 means an inventory is incomplete, which takes precedence. Exit 1 means no
report could be made.

Vast resources are compared only for a proven personal account. Volume
listings are incomplete, so the report normally exits 3.
"""


def _shared() -> list[click.Parameter]:
    return [
        click.Option(["--json", "as_json"], is_flag=True, help="Print JSON."),
        click.Option(
            ["--config-file"],
            type=click.Path(path_type=Path, dir_okay=False),
            help="Use this configuration file.",
        ),
    ]


def _invoke(
    host: Callable[[], ReportHost] | None,
    mode: str,
    /,
    **flags: Unpack[_Flags],
) -> None:
    # Parsing and --help must not pay for, or depend on, the library.
    from compute_ops.cli.report_run import ReportArguments, run_report  # noqa: PLC0415

    done = run_report(host, ReportArguments(mode=mode, **flags))
    click.echo(done.text, nl=not done.text.endswith("\n"))
    raise click.exceptions.Exit(done.exit_code)


def status_command(host: Callable[[], ReportHost] | None = None) -> click.Command:
    """Build `status`; ``host`` supplies providers, account proof and the clock."""
    params: list[click.Parameter] = [
        click.Option(
            ["--all", "show_all"], is_flag=True, help="List other resources too."
        ),
        click.Option(["--charges"], is_flag=True, help="Also read billed charges."),
        *_shared(),
    ]
    callback = partial(_invoke, host, "status")
    return click.Command("status", params=params, callback=callback, help=_STATUS_HELP)


def reconcile_command(host: Callable[[], ReportHost] | None = None) -> click.Command:
    """Build `reconcile`; ``host`` supplies providers, account proof, clock."""
    callback = partial(_invoke, host, "reconcile")
    return click.Command(
        "reconcile", params=_shared(), callback=callback, help=_RECONCILE_HELP
    )


status = status_command()
reconcile = reconcile_command()
