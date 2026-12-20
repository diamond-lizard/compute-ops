#!/usr/bin/env python3
# Say where a backup stage or published bundle may be after a failure.
"""Messages only: every path named here is kept and never deleted."""

import os
from enum import Enum, auto
from typing import TYPE_CHECKING

from compute_ops.core.state.backup_parent import named

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

type Identity = tuple[int, int]


class Where(Enum):
    """Where the stage is after a failed rename."""

    UNMOVED = auto()
    MOVED = auto()
    UNKNOWN = auto()


def locate(parent: int, name: str, identity: Identity) -> Where:
    """Find the stage by its own name; prove only what the descriptor shows."""
    try:
        current = named(parent, name)
    except OSError:
        return Where.UNKNOWN
    if current == identity:
        return Where.UNMOVED
    return Where.MOVED if current is None else Where.UNKNOWN


def publication_failure(where: Where, stage: Path, final: Path) -> str:
    """Report the retained stage, or the final path that may hold the bundle."""
    if where is Where.UNMOVED:
        return f"Backup publication failed; stage kept: {stage}"
    if where is Where.MOVED:
        return (
            "Backup publication failed after the rename; the complete "
            f"verified backup may exist at: {final}"
        )
    return (
        "Backup publication failed with an unknown outcome; the stage may "
        f"remain at {stage} or the verified backup may exist at: {final}"
    )


def unconfirmed(final: Path) -> str:
    """Report a renamed output whose identity or sync could not be confirmed."""
    return f"Backup output may exist but is unconfirmed: {final}"


def capture_failure(stages: Iterable[Path]) -> str:
    """Name the first stage that a failed capture left behind, if any."""
    message = "Cannot capture a verified state backup; inspect local storage"
    kept = next((str(path) for path in stages if os.path.lexists(path)), None)
    return message if kept is None else f"{message}; incomplete stage kept: {kept}"
