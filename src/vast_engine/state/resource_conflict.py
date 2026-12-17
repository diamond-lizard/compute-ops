#!/usr/bin/env python3
# Name the refusal for a provider identity that is already managed.
"""Callers distinguish a managed resource from other state failures."""

from vast_engine.state.schema import StateError


class ResourceConflictError(StateError):
    """An observed provider identity is already managed by another record."""
