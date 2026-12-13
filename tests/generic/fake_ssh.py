"""An SSH transport that answers from a script rather than from a machine.

A working stand-in rather than a mock: it records what it was asked to do and
answers as a real instance might, so that waiting, mounting and host-key logic
are all exercised for real without a machine, a network, or a rented instance.
"""

from collections.abc import Sequence
from pathlib import Path

from vast_engine.command_runner import CommandResult
from vast_engine.ssh_target import SshTarget
from vast_engine.ssh_transport import Probe, Reachability


class ScriptedSsh:
    """Answers each probe and command with the next answer it was given."""

    def __init__(
        self,
        probes: Sequence[Probe] = (),
        results: Sequence[CommandResult] = (),
    ) -> None:
        """Store the probe answers and command results, in the order given."""
        self.probes = list(probes)
        self.results = list(results)
        self.commands: list[str] = []
        self.uploads: list[tuple[Path, str]] = []
        self.detached: list[str] = []

    def probe(self, target: SshTarget) -> Probe:
        """Return the next scripted probe answer, repeating the last one."""
        del target
        return self.probes.pop(0) if len(self.probes) > 1 else self.probes[0]

    def run(self, target: SshTarget, command: str) -> CommandResult:
        """Record the command and return the next scripted result."""
        del target
        self.commands.append(command)
        if len(self.results) > 1:
            return self.results.pop(0)
        return self.results[0]

    def upload(self, target: SshTarget, source: Path, destination: str) -> None:
        """Record a file that would have been copied onto the instance."""
        del target
        self.uploads.append((source, destination))

    def launch_detached(self, target: SshTarget, command: str) -> CommandResult:
        """Record a command that would have been left running."""
        del target
        self.detached.append(command)
        return CommandResult(0, "", "")


def ready(fingerprint: str = "SHA256:first") -> Probe:
    """Return a probe answer from an instance that is up and trusts the key."""
    return Probe(Reachability.READY, "connected", fingerprint)


def unreachable() -> Probe:
    """Return a probe answer from an instance that is not accepting anything yet."""
    return Probe(Reachability.UNREACHABLE, "Connection refused")


def refused() -> Probe:
    """Return a probe answer from an instance that rejected the configured key."""
    return Probe(Reachability.REFUSED, "Permission denied (publickey)")


def key_changed() -> Probe:
    """Return a probe answer from a host presenting a different key than before."""
    return Probe(Reachability.KEY_CHANGED, "REMOTE HOST IDENTIFICATION HAS CHANGED")


def target(instance_vast_id: int = 4242) -> SshTarget:
    """Return somewhere to connect to, with the configured key."""
    return SshTarget(
        instance_vast_id=instance_vast_id,
        host="ssh5.vast.ai",
        port=10600,
        private_key_path=Path("/home/operator/.ssh/vast-ai"),
    )
