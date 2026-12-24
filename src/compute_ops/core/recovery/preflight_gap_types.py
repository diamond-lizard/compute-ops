#!/usr/bin/env python3
# Name the parts of a state tree whose evidence could not be read.
"""A gap carries only stable labels and a local ID, never stored content."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


class GapSection(StrEnum):
    """The part of a tree whose evidence could not be read."""

    NAMESPACE = "namespace"
    DATABASE = "database"
    INSTALLATION = "installation"
    BINDINGS = "bindings"
    ATTEMPTS = "attempts"
    ATTEMPT = "attempt"
    DELETES = "deletes"
    RESOURCES = "resources"
    TERMS = "terms"
    RECOVERY = "recovery"


class GapReason(StrEnum):
    """A stable, sanitized cause; never exception text or file contents."""

    LOST_ACTIVE = "lost_active"
    MISSING = "missing"
    UNREADABLE = "unreadable"
    INVALID = "invalid"
    OLDER_SCHEMA = "older_schema"


@dataclass(frozen=True, slots=True, kw_only=True)
class InspectionGap:
    """One unread part; ``subject`` is a local 32-hex ID or None."""

    path: Path
    section: GapSection
    reason: GapReason
    subject: str | None
