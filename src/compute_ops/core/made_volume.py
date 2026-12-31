#!/usr/bin/env python3
# Imported by the original observation: which listed match may be a new volume.
"""A name match alone is not enough where the reply or the records say otherwise."""

from typing import TYPE_CHECKING

from compute_ops.core.state.candidates import volume_on_record
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.terms import VolumeTerms
from compute_ops.providers.base.provider_observation import ExactMatch, Inconclusive

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.resources import Target
    from compute_ops.providers.base.provider_observation import LookupResult


def requested_machine(attempt: Attempt) -> int | None:
    """Return the machine a volume create was requested on; None for an instance."""
    terms = attempt.quote.terms
    return terms.machine_id if isinstance(terms, VolumeTerms) else None


def proven_volume(
    root: Path, attempt: Attempt, found: LookupResult[Target]
) -> LookupResult[Target]:
    """Keep a volume match only if the reply and the local records allow it.

    Where the create reply named an ID, no other ID is ever taken. An ID which a
    volume record or another confirmed attempt holds is not new.
    """
    terms = attempt.quote.terms
    if not isinstance(terms, VolumeTerms) or not isinstance(found, ExactMatch):
        return found
    ref = found.value.identity
    if terms.named_id not in (None, ref.native_id):
        return Inconclusive.AMBIGUOUS_MATCH
    with installation(root) as tree, snapshot(tree) as db:
        held = volume_on_record(db, attempt.attempt_id, ref)
    return Inconclusive.AMBIGUOUS_MATCH if held else found
