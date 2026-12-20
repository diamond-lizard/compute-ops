"""Telling apart the reasons a connection to an instance did not work.

ssh reports everything as a non-zero exit status, so what actually happened has
to be read from what it said. The distinction that matters most is between an
instance that is not accepting connections yet --- ordinary while one boots, and
worth waiting out --- and a key that was refused, which waiting cannot fix.

Anything unrecognised counts as not reachable yet rather than as a refusal, so a
message this project has not seen before delays a run at worst, instead of
abandoning an instance already being paid for.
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


def diagnose(result: CommandResult) -> Probe:
    """Return what one connection attempt actually found."""
    if result.status == 0:
        return Probe(Reachability.READY, "connected")
    said = f"{result.stderr}\n{result.stdout}".lower()
    if any(marker in said for marker in KEY_CHANGED_MARKERS):
        return Probe(Reachability.KEY_CHANGED, first_line(result.stderr))
    if any(marker in said for marker in REFUSED_MARKERS):
        return Probe(Reachability.REFUSED, first_line(result.stderr))
    return Probe(Reachability.UNREACHABLE, first_line(result.stderr))


def first_line(text: str) -> str:
    """Return the first line of ssh's complaint, for a message worth reading."""
    stripped = text.strip()
    return stripped.splitlines()[0].strip() if stripped else "no explanation given"
