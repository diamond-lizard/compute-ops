#!/usr/bin/env python3
# Registered by the command group; run as `compute-ops adopt --help`.
"""Declare adoption and host-key recording without loading the library."""

from functools import partial
from typing import TYPE_CHECKING

import click

from compute_ops.cli.resource_action_params import (
    VastTarget,
    config_option,
    selected,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.cli.resource_action_host import ResourceHost

_ADOPT_HELP = """Record an existing tool-labelled resource in local state.

Give exactly one of --instance or --volume. The account is only read. With no
local state yet, a terminal question first shows where to store it and creates
it, even if adoption is then refused. The disposition is shown and confirmed at
a terminal; there is no --yes. It also keeps a returned instance.

\b
Exit codes: 0 recorded, 1 refused or declined, 2 invalid usage.
"""
_RECORD_HELP = """Pin the host key of the recorded instance <provider>:<id>.

Obtain the SHA256 fingerprint independently of this tool, for example from the
provider console. You are asked for it at a terminal, then for the old one if a
recorded key moves or changes, and then to confirm. The endpoint's key is read
with ssh-keyscan (Ed25519 first, then ECDSA, then RSA) and must match. Nothing
logs in and there is no --yes.

\b
Exit codes: 0 recorded, 1 refused or declined, 2 invalid usage.
"""


def _adopt(
    host: Callable[[], ResourceHost] | None,
    /,
    instance: tuple[tuple[str, str], ...],
    volume: tuple[tuple[str, str], ...],
    config_file: Path | None,
) -> None:
    kind, ref = selected({"instance": instance, "volume": volume})
    # Parsing and --help must not pay for, or depend on, the library.
    from compute_ops.cli.resource_action_adopt import run_adopt  # noqa: PLC0415

    run_adopt(host, kind, ref, config_file)


def _record(
    host: Callable[[], ResourceHost] | None,
    /,
    target: tuple[str, str],
    config_file: Path | None,
) -> None:
    from compute_ops.cli.resource_action_host_key import (  # noqa: PLC0415
        run_record,
    )

    run_record(host, target, config_file)


def adopt_command(host: Callable[[], ResourceHost] | None = None) -> click.Command:
    """Build ``adopt``; ``host`` supplies environment, account and consent."""
    params: list[click.Parameter] = [
        click.Option(["--instance"], type=VastTarget(), multiple=True),
        click.Option(["--volume"], type=VastTarget(), multiple=True),
        config_option(),
    ]
    return click.Command(
        "adopt", params=params, callback=partial(_adopt, host), help=_ADOPT_HELP
    )


def record_command(host: Callable[[], ResourceHost] | None = None) -> click.Command:
    """Build ``record-host-key``; ``host`` also supplies the key scanner."""
    params: list[click.Parameter] = [
        click.Argument(["target"], type=VastTarget()),
        config_option(),
    ]
    return click.Command(
        "record-host-key",
        params=params,
        callback=partial(_record, host),
        help=_RECORD_HELP,
    )


adopt = adopt_command()
record_host_key = record_command()
