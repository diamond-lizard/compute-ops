#!/usr/bin/env python3
# Name resources after their attempts and recognise those names, short or long.
"""Only a complete tool name identifies a resource; a similar one never does."""

import re
from typing import Final

# A name is the prefix, "_" and the last hex digits of its attempt ID.
SUFFIX_LENGTH: Final = 8
# A tool may have a longer prefix, but no new name is made from one.
NEW_PREFIX_LIMIT: Final = 11
_PREFIX_LIMIT: Final = 31
_SHORT: Final = re.compile(rf"[0-9a-f]{{{SUFFIX_LENGTH}}}")
# The whole attempt ID, which earlier releases used.
_LONG: Final = re.compile(r"[0-9a-fA-F]{32}")


def validate_label_prefix(prefix: str, limit: int = _PREFIX_LIMIT) -> None:
    """Reject a prefix with invalid characters or more than ``limit`` of them."""
    if re.fullmatch(rf"[A-Za-z0-9_]{{1,{limit}}}", prefix) is None:
        message = "Invalid attempt label prefix"
        raise ValueError(message)


def tool_label(prefix: str, attempt_id: str) -> str:
    """Name the resource which this attempt creates."""
    return f"{prefix}_{attempt_id[-SUFFIX_LENGTH:]}"


def is_tool_label(prefix: str, label: str) -> bool:
    """Say whether the whole label is a name of the tool with this prefix."""
    owner, separator, suffix = label.rpartition("_")
    if not separator or owner != prefix:
        return False
    short = len(prefix) <= NEW_PREFIX_LIMIT and _SHORT.fullmatch(suffix) is not None
    return short or _LONG.fullmatch(suffix) is not None
