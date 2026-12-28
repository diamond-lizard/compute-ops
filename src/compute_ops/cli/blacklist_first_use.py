#!/usr/bin/env python3
# Imported by compute_ops.cli.blacklist_run when add finds no records.
"""Ask as a first rental does, then create the state with the machines listed."""

from typing import TYPE_CHECKING

from compute_ops.cli.action_binding import agreed_first_state
from compute_ops.cli.action_session import opened_session, warn_unclosed
from compute_ops.cli.resource_action_run import reported
from compute_ops.config.read_access import read_access
from compute_ops.maintenance import (
    blacklist_machines,
    blacklist_machines_on_new_state,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.cli.action_session import ActionHost
    from compute_ops.config.effective_values import Inputs
    from compute_ops.config.read_access import ReadAccess
    from compute_ops.maintenance import Addition, MachineIds

# The provider, the numbers and the reason, if one was given.
type Wanted = tuple[str, MachineIds, str | None]


def add_to_new_state(
    host: ActionHost,
    inputs: Inputs,
    place: tuple[Path, Path],
    wanted: Wanted,
    clock: Callable[[], int],
) -> Addition:
    """List the machines where no records were found, after a terminal answer.

    ``place`` is the configured state directory and where it really leads. The
    provider settings are read and the credential opened only here. State which
    another process has created meanwhile gets an ordinary add.
    """
    access = read_access(inputs, wanted[0])
    with reported():
        return _listed(host, access, place, wanted, clock)


def _listed(
    host: ActionHost,
    access: ReadAccess,
    place: tuple[Path, Path],
    wanted: Wanted,
    clock: Callable[[], int],
) -> Addition:
    """Add in one session; stored entries stand if closing the session fails."""
    configured, root = place
    provider, machine_ids, reason = wanted
    done: Addition | None = None
    try:
        with opened_session(host, root, access) as session:
            agreed = agreed_first_state(session, host.confirmation, configured)
            done = (
                blacklist_machines(root, provider, machine_ids, clock, reason)
                if agreed is None
                else blacklist_machines_on_new_state(
                    *agreed, provider, machine_ids, reason
                )
            )
    except Exception as error:
        if done is None:
            raise
        warn_unclosed(error)
    return done
