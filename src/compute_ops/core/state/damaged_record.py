#!/usr/bin/env python3
# Name the refusal for a saved record that is missing or unreadable.
"""Callers distinguish a damaged record from other state failures."""

from compute_ops.core.state.schema import StateError


class DamagedRecordError(StateError):
    """A saved record that this operation needs is missing or unreadable."""


class UnreadableRecordError(DamagedRecordError):
    """A saved record exists, but its content cannot be decoded."""
