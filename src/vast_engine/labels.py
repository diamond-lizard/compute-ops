#!/usr/bin/env python3
# Validate tool prefixes and recognise complete attempt labels.
"""Only full tool-and-attempt labels identify resources for reporting."""

import re


def validate_label_prefix(prefix: str) -> None:
    """Reject prefixes too long for the complete label or with invalid characters."""
    if re.fullmatch(r"[A-Za-z0-9_]{1,31}", prefix) is None:
        message = "Invalid attempt label prefix"
        raise ValueError(message)


def parse_label(prefix: str, label: str) -> str | None:
    """Return the exact attempt ID when the whole label belongs to the tool."""
    owner, separator, attempt_id = label.rpartition("_")
    if not separator or owner != prefix:
        return None
    return attempt_id if re.fullmatch(r"[0-9a-fA-F]{32}", attempt_id) else None
