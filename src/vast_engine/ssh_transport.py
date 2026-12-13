"""The SSH surface every component that touches an instance is built on.

Defined once, and in full, before the first thing that uses it: waiting for an
instance, checking a mounted volume, staging a run's files, launching a program
that outlives the connection, and asking afterwards what became of it all need
it, and each growing its own would mean four incompatible fakes as well.

Depending on this rather than on the `ssh` command directly is what lets all of
those be exercised without a machine, a network, or a rented instance.
"""

from enum import StrEnum
from pathlib import Path
from typing import Protocol

from vast_engine.command_runner import CommandResult
from vast_engine.ssh_target import SshTarget


class Reachability(StrEnum):
    """What one attempt to connect to an instance found.

    ``UNREACHABLE`` and ``REFUSED`` are kept apart deliberately: the first is
    ordinary while an instance is still booting and is worth waiting out, and
    the second means the configured key was rejected, which no amount of waiting
    will change.
    """

    READY = "ready"
    UNREACHABLE = "unreachable"
    REFUSED = "refused"
    KEY_CHANGED = "key changed"


class Probe:
    """What an attempt to connect found, and the key the host presented."""

    def __init__(
        self,
        outcome: Reachability,
        detail: str,
        fingerprint: str = "",
    ) -> None:
        """Record the outcome, what was seen, and any fingerprint offered."""
        self.outcome = outcome
        self.detail = detail
        self.fingerprint = fingerprint


class SshTransport(Protocol):
    """Everything this project ever asks of an SSH connection."""

    def probe(self, target: SshTarget) -> Probe:
        """Try to connect, reporting what happened rather than raising."""
        ...

    def run(self, target: SshTarget, command: str) -> CommandResult:
        """Run one command on the instance and collect what it said."""
        ...

    def upload(self, target: SshTarget, source: Path, destination: str) -> None:
        """Copy one local file onto the instance."""
        ...

    def launch_detached(self, target: SshTarget, command: str) -> CommandResult:
        """Start a command that outlives the connection that started it."""
        ...
