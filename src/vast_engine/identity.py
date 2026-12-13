#!/usr/bin/env python3
# Use ResourceId with an explicit resource kind for provider-neutral lookups.
"""Identify resources without interpreting provider-assigned identifiers."""

from dataclasses import dataclass
from enum import StrEnum


class ResourceKind(StrEnum):
    """Separate resource namespaces even when the native identifiers coincide."""

    INSTANCE = "instance"
    VOLUME = "volume"


def nonempty_text(value: object, field: str) -> str:
    """Require nonempty text without converting, trimming or folding the value."""
    if not isinstance(value, str):
        message = f"Expected text for {field}"
        raise TypeError(message)
    if not value:
        message = f"Expected nonempty text for {field}"
        raise ValueError(message)
    return value


@dataclass(frozen=True, slots=True)
class ResourceId:
    """An opaque native identifier scoped to a provider, not a resource kind."""

    provider: str
    native_id: str

    def __post_init__(self) -> None:
        """Reserve the first colon for qualification; leave the suffix untouched."""
        if ":" in nonempty_text(self.provider, "provider"):
            message = "Provider name cannot contain a colon"
            raise ValueError(message)
        nonempty_text(self.native_id, "native ID")
