"""Reading back what a launched run left on the instance.

Two questions, asked of the instance itself rather than of any local record:
whether the run has written its completion record yet, and whether the process
that would write it is still alive. Between them they distinguish a run still
going from one that finished, and both from one killed outright before it could
record anything.

The liveness check asks after the exact process the wrapper wrote down, not
after anything matching the command, so a second run of the same program on the
same instance is never mistaken for this one.
"""

import shlex

from vast_engine.instance_access import Access
from vast_engine.run_workspace import RunWorkspace


def completion_command(workspace: RunWorkspace) -> str:
    """Return the command that reads a run's completion record, if it has one."""
    return f"cat {shlex.quote(workspace.status)} 2>/dev/null"


def liveness_command(workspace: RunWorkspace) -> str:
    """Return the command that asks whether the run's own process is alive."""
    pid = shlex.quote(workspace.pid)
    return f'test -r {pid} && kill -0 "$(cat {pid})" 2>/dev/null'


def read_completion(access: Access, workspace: RunWorkspace) -> int | None:
    """Return the exit status the run recorded, or None if it recorded none.

    Anything that is not a number is treated as no answer at all: a completion
    record has one job, and one that cannot be read establishes nothing.
    """
    asked = access.transport.run(access.target, completion_command(workspace))
    if asked.status != 0:
        return None
    written = asked.stdout.strip()
    return int(written) if is_status(written) else None


def is_status(written: str) -> bool:
    """Return whether what a run recorded is really an exit status."""
    return written.removeprefix("-").isdigit()


def is_alive(access: Access, workspace: RunWorkspace) -> bool:
    """Return whether the instance still has this run's own process running."""
    asked = access.transport.run(access.target, liveness_command(workspace))
    return asked.status == 0
