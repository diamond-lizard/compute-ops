#!/usr/bin/env python3
# Name the kinds of next step a blocked replacement offers; imported, never run.
"""A step says what to resolve or check; the command line spells it out."""

from dataclasses import dataclass
from enum import StrEnum


class StepKind(StrEnum):
    """Resolutions, or checks where none exists; restoring releases nothing."""

    SETTLE_ATTEMPT = "settle_attempt"
    SETTLE_UNPRICED_VOLUME = "settle_unpriced_volume"
    SETTLE_UNPRICED_INSTANCE = "settle_unpriced_instance"
    DESTROY_UNPRICED_INSTANCE = "destroy_unpriced_instance"
    DESTROY_UNPRICED_FORGOTTEN = "destroy_unpriced_forgotten"
    CHECK_INSTANCE_CREATION = "check_instance_creation"
    CHECK_VOLUME_CREATION = "check_volume_creation"
    CHECK_UNKNOWN_CREATION = "check_unknown_creation"
    RESOLVE_INSTANCE = "resolve_instance"
    CHECK_UNREADABLE_INSTANCE = "check_unreadable_instance"
    CHECK_DAMAGED_INSTANCE = "check_damaged_instance"
    RESOLVE_FORGOTTEN = "resolve_forgotten"
    RESOLVE_VOLUME = "resolve_volume"
    PRESERVING_SNAPSHOT = "preserving_snapshot"


@dataclass(frozen=True, slots=True, kw_only=True)
class Step:
    """One recovery step: local attempt ID, or qualified instance or volume."""

    kind: StepKind
    argument: str | None
