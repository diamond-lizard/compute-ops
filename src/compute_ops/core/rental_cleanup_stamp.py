#!/usr/bin/env python3
# Read a rental's label once, proving local state did not move around the read.
"""A lookup that touched local state cannot stand as evidence for a later step."""

from typing import TYPE_CHECKING

from compute_ops.core.create_attempt_lookup import observe_original
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.create_attempt_types import AttemptLookup
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.resources import Target
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.providers.base.provider_observation import LookupResult


def observed(
    root: Path, attempt: Attempt, lookup: AttemptLookup
) -> tuple[LookupResult[Target], Stamp]:
    """Return the one observation with the stamp read before it, still current."""
    before = local_evidence(root).observed
    seen = observe_original(attempt, lookup)
    if local_evidence(root).observed != before:
        message = "Local state changed during the label lookup"
        raise StateError(message)
    return seen, before
