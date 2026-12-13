"""Errors raised when an instance cannot be reached, or cannot be trusted.

These are deliberately different from one another. An instance that is not yet
accepting connections is ordinary and worth waiting for; a key that was refused
is not, and no amount of waiting will change it; a host key that has changed
during one instance's life is a reason to stop and say so plainly.
"""

from pathlib import Path


class SshError(Exception):
    """Base class for every failure to reach or trust an instance."""


class SshAuthenticationError(SshError):
    """Raised when the configured key was genuinely refused.

    Raised only once the instance itself has been reported running: while it
    is still coming up, its gateway rejects keys that have not been put in
    place yet, and that ordinary condition is waited out instead. Once up, a
    refusal cannot be waited out, and nothing else is tried --- the configured
    key is the only key speakjump-ops ever offers.
    """

    def __init__(self, destination: str, key_path: Path, detail: str) -> None:
        """Record where the connection was refused, and with which key."""
        self.destination = destination
        self.key_path = key_path
        message = (
            f"{destination} refused the configured SSH key {key_path}; no other "
            f"key is tried. Register the matching public key with vast.ai and "
            f"rent again, or point your configuration at the right key: {detail}"
        )
        super().__init__(message)


class HostKeyChangedError(SshError):
    """Raised when an instance's host key is not the one first recorded.

    Recorded against the instance's own identifier rather than the address it
    answers on, so this only ever fires for the same instance changing its key
    --- never for a recycled address belonging to a different one.
    """

    def __init__(self, instance_vast_id: int, expected: str, found: str) -> None:
        """Record which instance changed, and what it changed from and to."""
        self.instance_vast_id = instance_vast_id
        self.expected = expected
        self.found = found
        message = (
            f"instance {instance_vast_id} now presents host key {found}, but "
            f"{expected} was recorded when it was first connected to. Something "
            f"is wrong: nothing has been run on it"
        )
        super().__init__(message)


class InstanceNeverReadyError(SshError):
    """Raised when an instance did not become reachable within its own bound.

    That bound exists only to recognise an instance that will never finish
    booting; it has nothing to do with how long real work may then take.
    """

    def __init__(self, instance_vast_id: int, seconds: float, detail: str) -> None:
        """Record which instance kept quiet, for how long, and what was seen."""
        self.instance_vast_id = instance_vast_id
        self.seconds = seconds
        message = (
            f"instance {instance_vast_id} was still not reachable over SSH after "
            f"{seconds:.0f}s. It is left running, and has not been destroyed: "
            f"{detail}"
        )
        super().__init__(message)
