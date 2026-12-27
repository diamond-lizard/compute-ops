"""Running a local program and collecting what it said.

Kept behind a small abstraction so that anything depending on an external
program --- `pass` here, `ssh` later --- can be given a scripted stand-in in a
test, rather than the test needing the real program, a real password store, or a
real machine to talk to.
"""

import subprocess
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Sequence


@dataclass(frozen=True)
class CommandResult:
    """What one finished command left behind."""

    status: int
    stdout: str
    stderr: str


class CommandRunner(Protocol):
    """Runs one command to completion and reports what it said."""

    def __call__(self, command: Sequence[str]) -> CommandResult:
        """Run a command and return its status and output.

        Raises FileNotFoundError when the program itself is not installed.
        """
        ...


def run_command(command: Sequence[str]) -> CommandResult:
    """Run a command to completion, capturing its output as text.

    No shell is involved: every argument is passed through as given, so nothing
    in an argument can be mistaken for shell syntax. A byte which is not text,
    such as one in a server's login banner, is replaced rather than raising.
    """
    completed = subprocess.run(  # noqa: S603
        list(command),
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
    )
    return CommandResult(completed.returncode, completed.stdout, completed.stderr)
