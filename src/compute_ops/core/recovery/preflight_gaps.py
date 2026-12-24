#!/usr/bin/env python3
# Turn a failed read into a stable, sanitized gap rather than into silence.
"""Only read faults are classified here; namespace and ownership errors pass."""

import re
import sqlite3
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from compute_ops.core.recovery.preflight_gap_types import (
    GapReason,
    GapSection,
    InspectionGap,
)
from compute_ops.core.recovery.preflight_types import Exposure
from compute_ops.core.state.schema import OlderSchemaError, StateError

if TYPE_CHECKING:
    from pathlib import Path

READ_ERRORS: Final = (sqlite3.Error, StateError, OSError, ValueError, TypeError)
_ID: Final = re.compile(r"[0-9a-f]{32}")


def reason_of(error: BaseException) -> GapReason:
    """Separate a missing file from an unreadable one and from rejected content."""
    if isinstance(error, OlderSchemaError):
        return GapReason.OLDER_SCHEMA
    cause = error.__cause__
    if isinstance(error, FileNotFoundError) or isinstance(cause, FileNotFoundError):
        return GapReason.MISSING
    system = (sqlite3.Error, OSError)
    if isinstance(error, system) or isinstance(cause, system):
        return GapReason.UNREADABLE
    return GapReason.INVALID


def safe_subject(value: object) -> str | None:
    """Keep only a well-formed local ID; anything else could echo stored data."""
    if isinstance(value, str) and _ID.fullmatch(value):
        return value
    return None


@dataclass(slots=True)
class Gaps:
    """Collect scoped failures for one database without dropping what was read."""

    path: Path
    found: list[InspectionGap] = field(default_factory=list)

    def note(
        self, section: GapSection, reason: GapReason, subject: object = None
    ) -> None:
        """Record a gap whose reason the caller already knows."""
        self.found.append(
            InspectionGap(
                path=self.path,
                section=section,
                reason=reason,
                subject=safe_subject(subject),
            )
        )

    def add(
        self, section: GapSection, error: BaseException, subject: object = None
    ) -> GapReason:
        """Record one gap and return its reason for the caller's own evidence."""
        reason = reason_of(error)
        self.note(section, reason, subject)
        return reason


def unseen(gaps: tuple[InspectionGap, ...] = ()) -> Exposure:
    """Describe a tree nothing was read from; every gap must explain why."""
    return Exposure(
        bindings=(),
        creates=(),
        unreadable_creates=(),
        volume_deletes=(),
        resources=(),
        charges=(),
        recovery=None,
        gaps=gaps,
        stamp=None,
    )
