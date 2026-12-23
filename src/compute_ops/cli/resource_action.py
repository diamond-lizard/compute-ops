#!/usr/bin/env python3
# Registered by the command group; run as `compute-ops destroy-instance --help`.
"""Declare the two destroy commands without loading the library."""

from functools import partial
from typing import TYPE_CHECKING

import click

from compute_ops.cli.resource_action_params import VastTarget, config_option

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.cli.resource_action_host import ResourceHost

_HELP = """Irreversibly destroy the {kind} <provider>:<id>.

What would be lost is shown first and must be confirmed at a terminal, or in
advance with --yes. While a restoration recovery is pending --yes is refused.
A deletion left pending keeps its original budget; a new one uses
cleanup_destroy_attempts and cleanup_destroy_wait_seconds. {other}

An API key with restricted permissions can hide resources; if unsure, confirm
in the Vast console first, before taking "not listed" to mean destroyed.

\b
Exit codes: 0 destroyed, 1 refused, declined or unconfirmed, 2 invalid usage.
"""
_OTHER = {
    "instance": "Volumes are never destroyed with an instance.",
    "volume": "All data on the volume is erased.",
}


def _invoke(
    host: Callable[[], ResourceHost] | None,
    kind: str,
    /,
    target: tuple[str, str],
    config_file: Path | None,
    *,
    yes: bool,
) -> None:
    # Parsing and --help must not pay for, or depend on, the library.
    from compute_ops.cli.resource_action_destroy import (  # noqa: PLC0415
        DestroyArguments,
        run_destroy,
    )

    run_destroy(host, DestroyArguments(kind, target, config_file, yes))


def destroy_command(
    kind: str, host: Callable[[], ResourceHost] | None = None
) -> click.Command:
    """Build ``destroy-instance`` or ``destroy-volume`` for the given kind."""
    params: list[click.Parameter] = [
        click.Argument(["target"], type=VastTarget()),
        config_option(),
        click.Option(["--yes"], is_flag=True, help="Confirm in advance."),
    ]
    return click.Command(
        f"destroy-{kind}",
        params=params,
        callback=partial(_invoke, host, kind),
        help=_HELP.format(kind=kind, other=_OTHER[kind]),
    )


destroy_instance = destroy_command("instance")
destroy_volume = destroy_command("volume")
