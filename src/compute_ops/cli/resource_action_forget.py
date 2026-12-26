#!/usr/bin/env python3
# Registered by the command group; run as `compute-ops forget --help`.
"""Declare the three forget selectors without loading the library."""

from functools import partial
from typing import TYPE_CHECKING

import click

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

_HELP = """Discard one local record that the account no longer backs.

Give exactly one selector. A resource is forgotten only when a complete listing
shows it absent. A rental attempt is a request to rent an instance, or to create
a volume, whose outcome is unknown, named by the 32-character ID that
compute-ops printed. An instance attempt is released only when no instance
carries its label; its request may still succeed later and bill. Nothing is
destroyed then, but a later rental may automatically delete the new volume made
for that rental attempt. --rental-attempt may ask you to dismiss a saved
instance ID; a wrong answer can leave an untracked instance billing. Vast is not
proven to return volume names, so no listing shows that a volume is absent. A
volume attempt is released only on your answer, after the whole volume list was
read: check the listed volumes in the Vast console first, as the volume may
still exist and bill.
Forgetting an instance the provider has never shown proves nothing about it:
check the Vast console first, as it may still exist and bill.
Confirmation is asked at a terminal; there is no --yes. An API key with
restricted permissions can hide resources, so a resource can look absent while
it still bills: if unsure, confirm in the Vast console first.

\b
Exit codes: 0 forgotten, 1 refused, declined or unverifiable, 2 invalid usage.
"""


def _invoke(
    host: Callable[[], ResourceHost] | None,
    /,
    instance: tuple[tuple[str, str], ...],
    volume: tuple[tuple[str, str], ...],
    rental_attempt: tuple[str, ...],
    config_file: Path | None,
) -> None:
    given: dict[str, tuple[tuple[str, str] | str, ...]]
    given = {"instance": instance, "volume": volume, "rental-attempt": rental_attempt}
    kind, value = selected(given)
    # Parsing and --help must not pay for, or depend on, the library.
    from compute_ops.cli.resource_action_forget_run import (  # noqa: PLC0415
        forget_attempt,
        forget_resource,
    )

    if isinstance(value, str):
        forget_attempt(host, value, config_file)
    else:
        forget_resource(host, kind, value, config_file)


def forget_command(host: Callable[[], ResourceHost] | None = None) -> click.Command:
    """Build the command; ``host`` supplies environment, account and consent."""
    params: list[click.Parameter] = [
        click.Option(["--instance"], type=VastTarget(), multiple=True),
        click.Option(["--volume"], type=VastTarget(), multiple=True),
        click.Option(["--rental-attempt"], type=AttemptId(), multiple=True),
        config_option(),
    ]
    return click.Command(
        "forget", params=params, callback=partial(_invoke, host), help=_HELP
    )


forget = forget_command()
