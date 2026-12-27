"""SSH operations for probing an instance, running commands and copying files."""

from enum import StrEnum
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.command_runner import CommandResult
    from compute_ops.providers.base.ssh_target import SshTarget


class Reachability(StrEnum):
    """What one attempt to connect to an instance found.

    ``UNREACHABLE`` and ``REFUSED`` are kept apart deliberately: the first is
    ordinary while an instance is still booting and is worth waiting out, and
    the second means the configured key was rejected, which is final only if it
    still is after a retry period that starts on a running instance.
    """

    READY = "ready"
    UNREACHABLE = "unreachable"
    REFUSED = "refused"
    KEY_CHANGED = "key changed"


class Probe:
    """What an attempt to connect found.

    Carries no key: what an instance presented is read back from the pin file
    under the installation's own checks, never taken from the connection.
    """

    def __init__(self, outcome: Reachability, detail: str) -> None:
        """Record the outcome and what was seen."""
        self.outcome = outcome
        self.detail = detail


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
