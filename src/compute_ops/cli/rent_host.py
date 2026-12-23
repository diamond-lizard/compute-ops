#!/usr/bin/env python3
# Imported by compute_ops.cli.rent_run; tests supply their own RentHost.
"""Add what a rental borrows beyond the shared provider session."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.api_interaction import Terminal, Waiting
from compute_ops.cli.action_session import live_action_host
from compute_ops.cli.local_maintenance_consent import ask_on_stderr
from compute_ops.core.command_runner import run_command

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.api_inputs import CommandRunner
    from compute_ops.cli.action_session import ActionHost


@dataclass(frozen=True, slots=True)
class RentHost:
    """The session services, the two later questions, commands and pacing.

    ``actions.confirmation`` asks for the rental consent; ``pace`` builds a
    bounded wait from a timeout and a polling interval in seconds.
    """

    actions: ActionHost
    charges: Terminal
    retry: Terminal
    runner: CommandRunner
    pace: Callable[[float, float], Waiting]


def live_rent_host() -> RentHost:
    """Use the live session services, ``ssh``, the terminal and real time."""
    terminal = Terminal(ask=ask_on_stderr)
    return RentHost(live_action_host(), terminal, terminal, run_command, Waiting)
