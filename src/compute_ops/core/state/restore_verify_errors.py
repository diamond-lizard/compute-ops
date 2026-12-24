#!/usr/bin/env python3
# The error for a backup this release cannot restore; imported, never run.
"""Carry detected and supported versions and say which release can restore it."""

from typing import Final

from compute_ops.core.state.schema import StateError

FORMAT: Final = "format version"
APPLICATION: Final = "application ID"
SCHEMA: Final = "schema version"


def _advice(what: str, detected: int, supported: int) -> str:
    if what == APPLICATION:
        return "this is not a state backup of this application"
    if detected < supported:
        return (
            "restore it with the release that made it or another compatible "
            "release, finish recovery there, then upgrade and run "
            "'compute-ops migrate-state' with the same config"
        )
    return "restore it with a compatible newer release"


class IncompatibleBackupError(StateError):
    """A backup this release cannot restore directly; nothing was migrated."""

    def __init__(self, what: str, detected: int, supported: int) -> None:
        """Keep the facts and explain which release can restore the backup."""
        self.what = what
        self.detected = detected
        self.supported = supported
        head = f"Unsupported backup {what}: detected {detected}, supported {supported}"
        super().__init__(f"{head}; {_advice(what, detected, supported)}")
