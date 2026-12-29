#!/usr/bin/env python3
# Registered by the command group; run as `compute-ops rent-instance --help`.
"""Declare the rent-instance command without loading the library."""

from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

import click

from compute_ops.cli.rent_help import RENT_HELP
from compute_ops.cli.search_values import QualifiedId

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Unpack

    from compute_ops.cli.rent_host import RentHost
    from compute_ops.cli.rent_values import RentValues


def _params() -> list[click.Parameter]:
    path = click.Path(path_type=Path, dir_okay=False)
    return [
        click.Argument(["quote"], type=QualifiedId(), metavar="OFFER"),
        click.Option(["--gpu-count"], type=int, help="Minimum number of GPUs."),
        click.Option(["--min-gpu-ram-gb"], type=float, help="Minimum VRAM per GPU."),
        click.Option(["--disk-gb"], type=int, help="Instance disk to allocate."),
        click.Option(["--image"], help="Image the instance runs."),
        click.Option(
            ["--volume"], type=QualifiedId(), help="Attach a volume; refused today."
        ),
        click.Option(
            ["--create-volume"], is_flag=True, help="New volume; refused today."
        ),
        click.Option(["--new-volume-gb"], type=int, help="Size of the new volume."),
        click.Option(
            ["--volume-offer"], type=QualifiedId(), help="Capacity for the new volume."
        ),
        click.Option(["--mount-path"], help="Where the volume is mounted."),
        click.Option(["--yes"], is_flag=True, help="Consent to the rental in advance."),
        click.Option(["--config-file"], type=path, help="Use this configuration file."),
    ]


def _invoke(
    host: Callable[[], RentHost] | None, /, **values: Unpack[RentValues]
) -> None:
    # Parsing and --help must not pay for, or depend on, the library.
    from compute_ops.cli.rent_outcome import emit  # noqa: PLC0415
    from compute_ops.cli.rent_run import run_rent  # noqa: PLC0415

    emit(run_rent(host, values))


def rent_instance_command(
    host: Callable[[], RentHost] | None = None,
) -> click.Command:
    """Build the command; ``host`` supplies the environment, session and people."""
    return click.Command(
        "rent-instance",
        params=_params(),
        callback=partial(_invoke, host),
        help=RENT_HELP,
    )


rent_instance = rent_instance_command()
