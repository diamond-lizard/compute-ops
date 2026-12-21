#!/usr/bin/env python3
# Name the outcomes of comparing a guest mount with a volume.
"""Outcome of comparing a guest mount with the expected volume identity."""

from enum import StrEnum


class IdentityResult(StrEnum):
    """Distinguish proven mismatch from incomplete evidence at a guest mount."""

    MATCH = "match"
    MISMATCH = "mismatch"
    INCONCLUSIVE = "inconclusive"
