#!/usr/bin/env python3
# Imported by the Vast rental and by rent-instance before either does anything else.
"""Refuse paid instance creation until it is established as safe to send."""

from compute_ops.core.rental_selection_types import Refusal, SelectionError

UNVERIFIED = (
    "Renting is not available yet: instance creation on Vast has not been "
    "verified. Nothing was sent or recorded."
)


def require_instance_creation(*, enabled: bool) -> None:
    """Raise ``SelectionError`` unless the session allows instance creation."""
    if not enabled:
        raise SelectionError(Refusal.CAPABILITY, UNVERIFIED)
