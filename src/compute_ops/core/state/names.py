#!/usr/bin/env python3
# Imported before and while a create is recorded: what a name is, and who has it.
"""Every table which keeps a name is asked for the whole name, never a part."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    import sqlite3

_KINDS: Final = "kind IN ('instance', 'volume') AND label = ?2"
_RECORDED: Final = (
    f"SELECT 1 FROM attempt WHERE provider = ?1 AND {_KINDS} "  # noqa: S608
    f"UNION ALL SELECT 1 FROM history_attempt WHERE provider = ?1 AND {_KINDS} "
    f"UNION ALL SELECT 1 FROM attempt_release WHERE provider = ?1 AND {_KINDS} "
    "UNION ALL SELECT 1 FROM resource WHERE provider = ?1 AND label = ?2"
)


@dataclass(frozen=True, slots=True)
class CheckedName:
    """A new attempt ID and its name, which was found on nothing."""

    attempt_id: str
    label: str


def recorded_name(db: sqlite3.Connection, provider: str, label: str) -> bool:
    """Say whether any local record of this provider carries exactly this name."""
    return db.execute(_RECORDED, (provider, label)).fetchone() is not None
