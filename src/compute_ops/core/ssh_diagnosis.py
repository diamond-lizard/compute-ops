"""Telling apart the reasons a connection to an instance did not work.

ssh reports everything as a non-zero exit status, so what actually happened has
to be read from what it said. The distinction that matters most is between an
instance that is not accepting connections yet --- ordinary while one boots, and
worth waiting out --- and a key that was refused, which is retried only for a
limited period once the instance is running.

Anything unrecognised counts as not reachable yet rather than as a refusal, so a
message this project has not seen before delays a run at worst, instead of
abandoning an instance already being paid for.

What is kept of ssh's complaint is the line that carries the meaning, not the
first one: a first connection opens with a note that the host was recorded, and
a changed key with a row of ``@``. It is still untrusted text.
"""

from typing import TYPE_CHECKING

from compute_ops.core.ssh_transport import Probe, Reachability

if TYPE_CHECKING:
    from compute_ops.core.command_runner import CommandResult

KEY_CHANGED_MARKERS = (
    "remote host identification has changed",
    "host key verification failed",
)
REFUSED_MARKERS = (
    "permission denied",
    "too many authentication failures",
    "no supported authentication methods",
    "authentication failed",
)
# Said before whatever matters, on the first connection to a host.
KNOWN_HOST_NOTICE = "warning: permanently added"


def diagnose(result: CommandResult) -> Probe:
    """Return what one connection attempt actually found."""
    if result.status == 0:
        return Probe(Reachability.READY, "connected")
    said = f"{result.stderr}\n{result.stdout}".lower()
    if any(marker in said for marker in KEY_CHANGED_MARKERS):
        line = meaningful_line(result, KEY_CHANGED_MARKERS)
        return Probe(Reachability.KEY_CHANGED, line)
    if any(marker in said for marker in REFUSED_MARKERS):
        line = meaningful_line(result, REFUSED_MARKERS)
        return Probe(Reachability.REFUSED, line)
    return Probe(Reachability.UNREACHABLE, meaningful_line(result))


def meaningful_line(result: CommandResult, markers: tuple[str, ...] = ()) -> str:
    """Return the line holding a marker, else the last thing ssh complained of."""
    lines = [
        line
        for raw in f"{result.stderr}\n{result.stdout}".splitlines()
        if (line := raw.strip("@ \t"))
        and not line.lower().startswith(KNOWN_HOST_NOTICE)
    ]
    marked = (x for x in lines if any(marker in x.lower() for marker in markers))
    return next(marked, lines[-1] if lines else "no explanation given")
