#!/usr/bin/env python3
# Check before any spend that the programs a rental needs can be started.
"""Only a failure to launch refuses; what a started program answers is ignored."""

import os
from typing import TYPE_CHECKING, Final

from compute_ops.core.rental_selection_types import Refusal, refuse
from compute_ops.core.ssh_fingerprints import KEYGEN_COMMAND, KeygenReader

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.core.command_runner import CommandRunner
    from compute_ops.core.state.pin_files import Reader

_SSH: Final = ("ssh", "-V")
# Lists the keys of an empty file: it neither asks anything nor writes anything.
_KEYGEN: Final = (KEYGEN_COMMAND, "-l", "-f", os.devnull)


def _started(run: CommandRunner, command: Sequence[str]) -> None:
    try:
        run(command)
    except OSError as error:
        name = command[0]
        refuse(
            Refusal.CAPABILITY,
            f"Cannot start {name} ({error.strerror or type(error).__name__}), so "
            "nothing was sent for a new rental. Install the OpenSSH client, make "
            f"sure {name} can be run and try again.",
        )


def require_programs(run: CommandRunner, reader: Reader) -> None:
    """Refuse unless ssh, and ssh-keygen where ``reader`` uses it, can be started."""
    _started(run, _SSH)
    if isinstance(reader, KeygenReader):
        _started(reader.run, _KEYGEN)
