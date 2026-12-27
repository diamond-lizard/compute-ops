"""Errors raised when an instance cannot be reached, or cannot be trusted.

These are deliberately different from one another. An instance that is not yet
accepting connections is ordinary and worth waiting for; a key still refused
long after a running instance first refused it is not; a host key that has
changed during one instance's life is a reason to stop and say so plainly.
"""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.reports.report_text import line_safe

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.identity import ResourceId


class SshError(Exception):
    """Base class for every failure to reach or trust an instance."""

    # Shown to the operator: adds no endpoint or key, and escapes what it quotes.
    cause: str = ""


class SshAuthenticationError(SshError):
    """Raised when the configured key was genuinely refused.

    Raised only once a retry period has passed since the first refusal seen
    after the instance was reported running: keys may be rejected because they
    have not been put in place yet, and that is waited out instead. Nothing
    else is tried --- the configured key is the only one offered.
    """

    def __init__(self, destination: str, key_path: Path, detail: str) -> None:
        """Record where the connection was refused, and with which key."""
        self.destination = destination
        self.key_path = key_path
        said = line_safe(detail)
        self.cause = f"; the configured SSH key was refused; ssh said: {said}"
        message = (
            f"{destination} refused the configured SSH key {key_path}; no other "
            f"key is tried. Register the matching public key with vast.ai and "
            f"rent again, or point your configuration at the right key: {detail}"
        )
        super().__init__(message)


def cause_of(error: Exception) -> str:
    """Return why reaching an instance failed, or nothing for any other error."""
    return error.cause if isinstance(error, SshError) else ""


class HostKeyChangedError(SshError):
    """Raised when an instance's host key is not the one first recorded.

    Recorded against the instance's own provider-qualified identity rather than
    the address it answers on, so this only ever fires for the same instance
    changing its key --- never for a recycled address belonging to a different
    one.
    """

    def __init__(self, instance: ResourceId, expected: str, found: str) -> None:
        """Record which instance changed, and what it changed from and to."""
        self.instance = instance
        self.expected = expected
        self.found = found
        said = line_safe(found)
        self.cause = f"; the host key is not the recorded one; ssh said: {said}"
        message = (
            f"instance {qualified(instance)} now presents host key {found}, but "
            f"{expected} was recorded when it was first connected to. Something "
            f"is wrong: nothing has been run on it"
        )
        super().__init__(message)


class InstanceNeverReadyError(SshError):
    """Raised when an instance did not become reachable within its own bound.

    That bound exists only to recognise an instance that will never finish
    booting; it has nothing to do with how long real work may then take.
    """

    def __init__(self, instance: ResourceId, seconds: float, detail: str) -> None:
        """Record which instance kept quiet, for how long, and what was seen."""
        self.instance = instance
        self.seconds = seconds
        self.cause = f"; last seen: {line_safe(detail)}"
        message = (
            f"instance {qualified(instance)} was still not reachable over SSH "
            f"after {seconds:.0f}s: {detail}"
        )
        super().__init__(message)
