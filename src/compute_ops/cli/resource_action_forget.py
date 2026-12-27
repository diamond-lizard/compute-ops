#!/usr/bin/env python3
# Registered by the command group; run as `compute-ops forget --help`.
"""Declare the three forget selectors without loading the library."""

from functools import partial
from typing import TYPE_CHECKING

import click

from compute_ops.cli.resource_action_forget_help import HELP
from compute_ops.cli.resource_action_params import (
    AttemptId,
    VastTarget,
    config_option,
    selected,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.cli.resource_action_host import ResourceHost


def _invoke(  # noqa: PLR0913
    host: Callable[[], ResourceHost] | None,
    /,
    instance: tuple[tuple[str, str], ...],
    volume: tuple[tuple[str, str], ...],
    rental_attempt: tuple[str, ...],
    config_file: Path | None,
    *,
    force: bool,
) -> None:
    given: dict[str, tuple[tuple[str, str] | str, ...]]
    given = {"instance": instance, "volume": volume, "rental-attempt": rental_attempt}
    kind, value = selected(given)
    if force and kind != "instance":
        message = "--force applies only to --instance"
        raise click.UsageError(message)
    # Parsing and --help must not pay for, or depend on, the library.
    from compute_ops.cli.resource_action_forget_run import (  # noqa: PLC0415
        forget_attempt,
        forget_resource,
    )

    if isinstance(value, str):
        forget_attempt(host, value, config_file)
    else:
        forget_resource(host, kind, value, config_file, force=force)


def forget_command(host: Callable[[], ResourceHost] | None = None) -> click.Command:
    """Build the command; ``host`` supplies environment, account and consent."""
    params: list[click.Parameter] = [
        click.Option(["--instance"], type=VastTarget(), multiple=True),
        click.Option(["--volume"], type=VastTarget(), multiple=True),
        click.Option(["--rental-attempt"], type=AttemptId(), multiple=True),
        click.Option(["--force"], is_flag=True),
        config_option(),
    ]
    return click.Command(
        "forget", params=params, callback=partial(_invoke, host), help=HELP
    )


forget = forget_command()
