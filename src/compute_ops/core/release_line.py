#!/usr/bin/env python3
# Imported wherever an unresolved creation is reported: the command releasing it.
"""Both kinds can be released; what the release rests on differs."""

from typing import Final

from compute_ops.providers.base.identity import ResourceKind

_HOW: Final = {
    ResourceKind.INSTANCE: (
        "releases it once complete listings show nothing with its label"
    ),
    ResourceKind.VOLUME: (
        "releases it after you have checked the listed volumes; it may still exist "
        "and bill"
    ),
}


def release_command(attempt_id: str, kind: ResourceKind, command: str) -> str:
    """Name the releasing command and what it takes, without naming the attempt."""
    return f"'{command} forget --rental-attempt {attempt_id}' {_HOW[kind]}"


def release_line(attempt_id: str, kind: ResourceKind, command: str) -> str:
    """Name the command which releases this attempt, and what it takes."""
    named = release_command(attempt_id, kind, command)
    return f"For the {kind.value} creation of attempt {attempt_id}: {named}"
