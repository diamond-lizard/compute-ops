#!/usr/bin/env python3
# Registered by the command group; run as `compute-ops blacklist --help`.
"""Declare the machine blacklist commands without loading the library."""

from functools import partial
from typing import TYPE_CHECKING

import click

from compute_ops.cli.blacklist_help import ADD_HELP, GROUP_HELP, LIST_HELP, REMOVE_HELP
from compute_ops.cli.blacklist_params import (
    MachineList,
    ReasonText,
    config_option,
    machine_params,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.cli.blacklist_host import Host
    from compute_ops.core.state.machine_ids import MachineIds


def _add(
    host: Callable[[], Host] | None,
    /,
    provider: str,
    machine_ids: MachineIds,
    reason: str | None,
    config_file: Path | None,
) -> None:
    # Parsing and --help must not pay for, or depend on, the library.
    from compute_ops.cli.blacklist_run import run_add  # noqa: PLC0415

    run_add(host, config_file, (provider, machine_ids), reason)


def _remove(
    host: Callable[[], Host] | None,
    /,
    provider: str,
    machine_ids: MachineIds,
    config_file: Path | None,
) -> None:
    from compute_ops.cli.blacklist_run import run_remove  # noqa: PLC0415

    run_remove(host, config_file, (provider, machine_ids))


def _list(
    host: Callable[[], Host] | None,
    /,
    machine_id: MachineIds | None,
    text: str | None,
    config_file: Path | None,
    *,
    as_json: bool,
) -> None:
    from compute_ops.cli.blacklist_run import run_list  # noqa: PLC0415

    run_list(host, config_file, (machine_id, text), as_json=as_json)


def blacklist_command(host: Callable[[], Host] | None = None) -> click.Group:
    """Build the command group; ``host`` supplies what the commands borrow."""
    reason = click.Option(["--reason"], type=ReasonText(), help="Why to list it.")
    filters = [
        click.Option(["--machine-id"], type=MachineList(), help="Only these."),
        click.Option(["--text"], help="Only entries whose text contains this."),
        click.Option(["--json", "as_json"], is_flag=True, help="Print JSON."),
    ]
    commands = [
        click.Command(
            "add",
            params=[*machine_params(adding=True), reason, config_option()],
            callback=partial(_add, host),
            help=ADD_HELP,
        ),
        click.Command(
            "remove",
            params=[*machine_params(), config_option()],
            callback=partial(_remove, host),
            help=REMOVE_HELP,
        ),
        click.Command(
            "list",
            params=[*filters, config_option()],
            callback=partial(_list, host),
            help=LIST_HELP,
        ),
    ]
    return click.Group("blacklist", commands=commands, help=GROUP_HELP)


blacklist = blacklist_command()
