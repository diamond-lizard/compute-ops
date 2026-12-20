#!/usr/bin/env python3
# Supply these validated inputs when recording a rental before its first dispatch.
"""Immutable recovery settings, independent of subsequent configuration changes."""

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.state.values import checked_integer, mount_path, require_enum

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId


class MountLevel(StrEnum):
    """Minimum acceptable evidence for this attachment."""

    ATTACHMENT = "attachment_mount"
    EXACT = "exact"


@dataclass(frozen=True, slots=True)
class Attachment:
    """A requested mount, with no existing ID only for newly allocated storage."""

    path: str
    level: MountLevel
    timeout_s: int
    existing: ResourceId | None = None

    def __post_init__(self) -> None:
        """Require a valid guest path, verification level and independent deadline."""
        mount_path(self.path)
        checked_integer(self.timeout_s, minimum=1)
        require_enum(self.level, MountLevel)


@dataclass(frozen=True, slots=True, kw_only=True)
class Rental:
    """Settings accepted before spending, including per-target cleanup limits."""

    prefix: str
    create_limit: int
    cleanup_limit: int
    cleanup_wait_s: int
    readiness_timeout_s: int
    attachment: Attachment | None = None

    def __post_init__(self) -> None:
        """Reserve label space for the separator and complete UUID suffix."""
        if not re.fullmatch(r"[A-Za-z0-9_]{1,31}", self.prefix):
            message = "Invalid attempt label prefix"
            raise ValueError(message)
        checked_integer(self.create_limit, minimum=1)
        checked_integer(self.cleanup_limit, minimum=1)
        checked_integer(self.cleanup_wait_s)
        checked_integer(self.readiness_timeout_s, minimum=1)
