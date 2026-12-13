"""Reaching instances with the system's own ssh and scp.

Each instance gets a known-hosts file of its own, named for its vast.ai
identifier. That is what makes trust-on-first-connect safe here: vast.ai recycles
proxy hosts and port numbers between instances, so a shared file would have one
instance's key filed under an address a later, unrelated instance answers on.

The concrete half of the transport lives here alone, so that everything built on
it can be exercised without a machine to connect to.
"""

import shlex
from pathlib import Path

from vast_engine.command_runner import CommandResult, CommandRunner, run_command
from vast_engine.openssh_options import scp_command, ssh_command
from vast_engine.ssh_diagnosis import diagnose
from vast_engine.ssh_fingerprints import read_fingerprint
from vast_engine.ssh_target import SshTarget
from vast_engine.ssh_transport import Probe, Reachability

PROBE_COMMAND = "true"


class OpenSshTransport:
    """Connects to instances with ssh, offering only the configured key."""

    def __init__(self, known_hosts_dir: Path, run: CommandRunner = run_command) -> None:
        """Store where per-instance known-hosts files live, and how to run things."""
        self._known_hosts_dir = known_hosts_dir
        self._run = run

    def known_hosts_for(self, target: SshTarget) -> Path:
        """Return the known-hosts file belonging to one instance alone."""
        self._known_hosts_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        return self._known_hosts_dir / f"{target.instance_vast_id}"

    def probe(self, target: SshTarget) -> Probe:
        """Try to connect, and report what was found rather than raising."""
        known_hosts = self.known_hosts_for(target)
        result = self._run(ssh_command(target, known_hosts, PROBE_COMMAND))
        probe = diagnose(result)
        if probe.outcome is not Reachability.READY:
            return probe
        return Probe(
            Reachability.READY,
            probe.detail,
            read_fingerprint(known_hosts, self._run),
        )

    def run(self, target: SshTarget, command: str) -> CommandResult:
        """Run one command on the instance and collect what it said."""
        return self._run(ssh_command(target, self.known_hosts_for(target), command))

    def upload(self, target: SshTarget, source: Path, destination: str) -> None:
        """Copy one local file onto the instance."""
        known_hosts = self.known_hosts_for(target)
        self._run(scp_command(target, known_hosts, source, destination))

    def launch_detached(self, target: SshTarget, command: str) -> CommandResult:
        """Start a command that outlives the connection that started it."""
        return self.run(target, detach(command))


def detach(command: str) -> str:
    """Return a command wrapped so that losing the connection cannot kill it.

    A new session puts it beyond the reach of the hangup the closing connection
    sends, and every stream is redirected so that nothing is left writing to a
    terminal that has gone.
    """
    return f"nohup setsid sh -c {shlex.quote(command)} </dev/null >/dev/null 2>&1 &"
