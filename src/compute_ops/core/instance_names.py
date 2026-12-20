#!/usr/bin/env python3
# Spell a provider-qualified instance identity the one way messages and paths agree on.
"""The first colon separates the provider; nothing after it is interpreted."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId


def qualified(identity: ResourceId) -> str:
    """Return the provider and native ID joined by the reserved first colon."""
    return f"{identity.provider}:{identity.native_id}"
