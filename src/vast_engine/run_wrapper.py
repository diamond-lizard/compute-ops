"""The small wrapper a run is launched inside, and what it leaves behind.

A command launched and then forgotten about tells nobody what became of it.
This wraps it in a few lines of shell that record the outcome on the instance
itself: a liveness marker while it runs, and, on every exit path including the
signals that would otherwise end it silently, a completion record holding its
exit status.

Those two files are the whole basis on which a run's outcome is judged later,
so both are written where they survive a lost connection, and the completion
record is renamed into place rather than written in place --- a half-written
status file read at the wrong moment would otherwise be taken for an answer.
"""

import posixpath
import shlex

from vast_engine.run_workspace import RunWorkspace

FINISH = (
    "finish() { printf '%s\\n' \"$1\" > \"$STATUS.part\" && "
    'mv "$STATUS.part" "$STATUS"; rm -f "$PIDFILE"; }'
)
FAIL = "fail() { finish 1; exit 1; }"
TRAPS = (
    "trap 'finish 129; exit 129' HUP",
    "trap 'finish 130; exit 130' INT",
    "trap 'finish 143; exit 143' TERM",
)
WRITE_PID = "printf '%s\\n' \"$$\" > \"$PIDFILE\""


def preamble(workspace: RunWorkspace) -> tuple[str, ...]:
    """Return the lines that prepare a run's directory and its bookkeeping."""
    return (
        f"STATUS={shlex.quote(workspace.status)}",
        f"PIDFILE={shlex.quote(workspace.pid)}",
        f"mkdir -p {shlex.quote(workspace.base)} || exit 1",
        FINISH,
        FAIL,
        *TRAPS,
    )


def log_directory(log: str) -> str | None:
    """Return the directory a log is written in, where the path names one."""
    return posixpath.dirname(log) or None


def log_preparation(workspace: RunWorkspace, log: str) -> tuple[str, ...]:
    """Return the line making a log's own directory, when it needs one.

    Placed after the move into the working directory, so that a log path given
    relative to it means what the caller meant by it. A log kept beside the
    run's other bookkeeping needs nothing: that directory already exists.
    """
    directory = log_directory(log)
    if directory is None or directory == workspace.base:
        return ()
    return (f"mkdir -p {shlex.quote(directory)} || fail",)


def wrapper_command(
    workspace: RunWorkspace,
    command: str,
    working_dir: str,
    log: str,
    marker: str,
) -> str:
    """Return the whole shell script one run is launched as.

    The command itself is inserted as given: it is the caller's, and quoting it
    would stop it being a command at all.
    """
    lines = (
        *preamble(workspace),
        f"printf '%s\\n' {shlex.quote(marker)} > {shlex.quote(workspace.marker)}",
        f"cd {shlex.quote(working_dir)} || fail",
        *log_preparation(workspace, log),
        WRITE_PID,
        f"{command} >> {shlex.quote(log)} 2>&1",
        "finish $?",
    )
    return "\n".join(lines)
