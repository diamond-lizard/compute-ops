"""Ready-to-use commands for reaching an instance and fetching its output.

Rendered here, once, so every place that tells the operator how to reach
what they rented says exactly what the system itself would dial. These are
strings for the operator to run, never something speakjump-ops executes:
fetching a run's output stays a deliberate, manual action, and this only
spares them rebuilding the address by hand.
"""

import shlex
from pathlib import Path

from vast_engine.openssh_options import (
    SCP_COMMAND,
    SSH_COMMAND,
    connection_options,
)
from vast_engine.ssh_target import SshTarget


def reach_command(target: SshTarget, known_hosts: Path) -> str:
    """Return the ssh command that reaches one instance, ready to paste."""
    return shlex.join(
        [
            SSH_COMMAND,
            *connection_options(target, known_hosts),
            "-p",
            str(target.port),
            target.destination,
        ]
    )


def fetch_command(
    target: SshTarget,
    known_hosts: Path,
    remote_path: str,
) -> str:
    """Return the scp command that copies one remote path back here."""
    return shlex.join(
        [
            SCP_COMMAND,
            *connection_options(target, known_hosts),
            "-P",
            str(target.port),
            f"{target.destination}:{remote_path}",
            ".",
        ]
    )
