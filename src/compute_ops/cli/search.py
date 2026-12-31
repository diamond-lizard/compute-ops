#!/usr/bin/env python3
# Registered by the command group; run as `compute-ops search --help`.
"""Declare the two marketplace search modes without loading the library."""

from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

import click

from compute_ops.cli.search_help import SEARCH_HELP
from compute_ops.cli.search_values import QualifiedId

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Unpack

    from compute_ops.cli.marketplace import Host
    from compute_ops.cli.search_values import SearchValues


def _params() -> list[click.Parameter]:
    return [
        click.Option(["--provider"], required=True, help="Provider to search."),
        click.Option(["--gpu-count"], type=int, help="Minimum number of GPUs."),
        click.Option(["--min-gpu-ram-gb"], type=float, help="Minimum VRAM per GPU."),
        click.Option(["--disk-gb"], type=int, help="GiB of disk to price."),
        click.Option(["--gpu-model"], help="Only this GPU model."),
        click.Option(
            ["--volume"], type=QualifiedId(), help="Fit this existing volume."
        ),
        click.Option(["--volume-offers"], is_flag=True, help="Search capacity."),
        click.Option(["--new-volume-gb"], type=int, help="GiB of capacity to price."),
        click.Option(["--filter", "filters"], multiple=True, help="Repeatable."),
        click.Option(["--json", "as_json"], is_flag=True, help="Print JSON."),
        click.Option(["--show-blacklisted"], is_flag=True, help="List hidden offers."),
        click.Option(
            ["--config-file"],
            type=click.Path(path_type=Path, dir_okay=False),
            help="Use this configuration file.",
        ),
    ]


def _invoke(host: Callable[[], Host] | None, /, **values: Unpack[SearchValues]) -> None:
    # Parsing and --help must not pay for, or depend on, the library.
    from compute_ops.cli.search_run import run_search  # noqa: PLC0415

    click.echo(run_search(host, values))


def search_command(host: Callable[[], Host] | None = None) -> click.Command:
    """Build the command; ``host`` supplies environment and provider access."""
    return click.Command(
        "search", params=_params(), callback=partial(_invoke, host), help=SEARCH_HELP
    )


search = search_command()
