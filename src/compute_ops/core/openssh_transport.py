"""Reaching instances with the system's own ssh and scp.

The transport is handed the one known-hosts file of the one instance it serves,
already validated by the state layer, and it never creates, repairs or looks
inside it. Each instance has a file of its own because vast.ai recycles proxy
hosts and port numbers between instances: a shared file would have one
instance's key filed under an address a later, unrelated instance answers on.

Only a probe may carry the bootstrap trust mode, and only while the instance's
first-use intent is pending; running commands and copying files always insist
on the recorded key.

The concrete half of the transport lives here alone, so that everything built on
it can be exercised without a machine to connect to.
"""

from typing import TYPE_CHECKING

from compute_ops.core.checked_copy import copied, upload_command
from compute_ops.core.command_runner import CommandResult, CommandRunner, run_command
from compute_ops.core.openssh_options import HostKeyTrust, ssh_command
from compute_ops.core.ssh_diagnosis import diagnose

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.ssh_transport import Probe
    from compute_ops.providers.base.ssh_target import SshTarget

PROBE_COMMAND = "true"


class OpenSshTransport:
    """Connects to one instance with ssh, offering only the configured key."""

    def __init__(
        self,
        known_hosts: Path,
        run: CommandRunner = run_command,
        *,
        trust: HostKeyTrust = HostKeyTrust.PINNED,
    ) -> None:
        """Store the validated known-hosts file, how to run things and probe trust."""
        self._known_hosts = known_hosts
        self._run = run
        self._trust = trust

    def probe(self, target: SshTarget) -> Probe:
        """Try to connect, and report what was found rather than raising."""
        command = ssh_command(target, self._known_hosts, self._trust, PROBE_COMMAND)
        return diagnose(self._run(command))

    def run(self, target: SshTarget, command: str) -> CommandResult:
        """Run one command on the instance and collect what it said."""
        pinned = HostKeyTrust.PINNED
        return self._run(ssh_command(target, self._known_hosts, pinned, command))

    def upload(self, target: SshTarget, source: Path, destination: str) -> None:
        """Copy one local file onto the instance, raising if scp does not succeed."""
        command = upload_command(target, self._known_hosts, source, destination)
        copied(self._run(command))
