"""Supervise a bounded set of fresh pytest process groups."""

import os
import signal
import subprocess
from collections.abc import Callable, Sequence
from time import monotonic, sleep

type Child = subprocess.Popen[bytes]
type Children = Sequence[Child]
_COUNT_ERROR = "Expected one or two XFS worker commands"


class WorkerError(RuntimeError):
    """A worker did not complete successfully."""


class UnsafeCleanupError(WorkerError):
    """A worker may still be using its private directory."""


def _exists(pid: int) -> bool:
    try:
        os.killpg(pid, 0)
    except ProcessLookupError:
        return False
    return True


def _remaining(children: Children) -> list[Child]:
    return [c for c in children if c.poll() is None or _exists(c.pid)]


def _drain(children: Children) -> list[Child]:
    until = monotonic() + 2
    pending = _remaining(children)
    while pending and monotonic() < until:
        sleep(0.05)
        pending = _remaining(pending)
    return pending


def _send(children: Children, sig: signal.Signals) -> None:
    for child in children:
        try:
            os.killpg(child.pid, sig)
        except ProcessLookupError:
            continue


def _stop(children: Children) -> None:
    _send(children, signal.SIGTERM)
    if remaining := _drain(children):
        _send(remaining, signal.SIGKILL)
        if _drain(remaining):
            message = "Unverified XFS worker cleanup"
            raise UnsafeCleanupError(message)


def _wait(children: Children, check_active: Callable[[], None]) -> None:
    pending = set(children)
    while pending:
        check_active()
        finished = [child for child in pending if child.poll() is not None]
        for child in finished:
            _verify_exit(child)
            pending.remove(child)
        if pending:
            sleep(0.05)
    check_active()


def _verify_exit(child: Child) -> None:
    if child.returncode or _exists(child.pid):
        message = (
            f"XFS worker {child.pid} exited {child.returncode}; failure or live group"
        )
        raise WorkerError(message)


def supervise(
    commands: Sequence[Sequence[str]], check_active: Callable[[], None]
) -> None:
    """Run and reap one or two process groups."""
    if len(commands) not in (1, 2):
        raise ValueError(_COUNT_ERROR)
    children: list[Child] = []
    try:
        for command in commands:
            check_active()
            children.append(subprocess.Popen(command, start_new_session=True))  # noqa: S603
        _wait(children, check_active)
    finally:
        try:
            _stop(_remaining(children))
        except (OSError, subprocess.SubprocessError) as error:
            message = "Could not stop XFS worker process groups"
            raise UnsafeCleanupError(message) from error
