"""An instance carrying one run, answering the questions asked about it.

A working stand-in rather than a mock: it answers the marker, completion and
liveness questions as a real instance in a given state would, so that launching
a run and judging its outcome are exercised for real without a machine, a
network, or anything rented.
"""

from pathlib import Path

from fake_ssh import ready, target

from vast_engine.command_runner import CommandResult
from vast_engine.instance_access import Access
from vast_engine.restart_marker import MARKER_COMMAND
from vast_engine.ssh_target import SshTarget
from vast_engine.ssh_transport import Probe

FOUND = CommandResult(0, "", "")
MISSING = CommandResult(1, "", "no such file or directory")


class RunningInstance:
    """Answers as an instance whose run is in one particular state."""

    def __init__(
        self,
        marker: str | None = "8891234",
        status: str | None = None,
        probe_answer: Probe | None = None,
        *,
        alive: bool = False,
    ) -> None:
        """Describe the instance: when it started, and how its run is doing."""
        self.marker = marker
        self.status = status
        self.alive = alive
        self.probe_answer = probe_answer or ready()
        self.commands: list[str] = []
        self.detached: list[str] = []
        self.uploads: list[tuple[Path, str]] = []

    def probe(self, target: SshTarget) -> Probe:
        """Answer as an instance that is, or is not, reachable."""
        del target
        return self.probe_answer

    def run(self, target: SshTarget, command: str) -> CommandResult:
        """Record the question and answer it as the instance would."""
        del target
        self.commands.append(command)
        return self.answer(command)

    def answer(self, command: str) -> CommandResult:
        """Return what this instance says to one particular question."""
        if command == MARKER_COMMAND:
            return said(self.marker)
        if "kill -0" in command:
            return FOUND if self.alive else MISSING
        if command.startswith("cat "):
            return said(self.status)
        return FOUND

    def upload(self, target: SshTarget, source: Path, destination: str) -> None:
        """Record a file that would have been copied onto the instance."""
        del target
        self.uploads.append((source, destination))

    def launch_detached(self, target: SshTarget, command: str) -> CommandResult:
        """Record a command that would have been left running."""
        del target
        self.detached.append(command)
        return CommandResult(0, "", "")


def said(answer: str | None) -> CommandResult:
    """Return an answer to a question, or a failure when there is none."""
    if answer is None:
        return MISSING
    return CommandResult(0, f"{answer}\n", "")


def access_to(instance: RunningInstance, state_dir: Path) -> Access:
    """Return the means of reaching one instance, recording under a directory."""
    return Access(transport=instance, target=target(), state_dir=state_dir)
