#!/usr/bin/env python3
# Describe a refused checked pin without changing the saved record.
"""The refusal for a pin that cannot be proven to belong to the endpoint reached."""

from compute_ops.core.state.schema import StateError


class UnverifiedPinError(StateError):
    """Raised when a recorded pin, the provider and local state do not agree.

    Nothing was run and nothing recorded was changed: the pin stays exactly as
    it was, and only an explicit, separate replacement can change it.
    """
