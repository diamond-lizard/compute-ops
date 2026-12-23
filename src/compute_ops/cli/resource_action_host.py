#!/usr/bin/env python3
# Imported by the resource command runners; tests supply their own ResourceHost.
"""Name what the resource commands borrow from the machine beyond a session."""

import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.cli.action_session import live_action_host
from compute_ops.core.command_runner import run_command

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.cli.action_session import ActionHost
    from compute_ops.core.command_runner import CommandRunner


@dataclass(frozen=True, slots=True)
class ResourceHost:
    """Session services, local commands, waiting and where scratch copies go.

    ``scratch`` of None uses the system's private temporary location.
    """

    session: ActionHost
    run: CommandRunner
    sleep: Callable[[float], None]
    scratch: Path | None


def live_resource_host() -> ResourceHost:
    """Use this process, local commands and real waiting; perform no I/O yet."""
    return ResourceHost(live_action_host(), run_command, time.sleep, None)
