#!/usr/bin/env python3
# Name the ID an attempt saved without proof, whichever way it came to be saved.
"""A candidate came from a damaged reply; a volume create reply may have named one."""

from typing import TYPE_CHECKING, Protocol

from compute_ops.core.state.terms import VolumeTerms

if TYPE_CHECKING:
    from compute_ops.core.state.terms import Quote


class Saved(Protocol):
    """What an attempt keeps of an ID it saved without proof."""

    @property
    def candidate_id(self) -> str | None:
        """Return the candidate saved from a damaged reply."""
        ...

    @property
    def quote(self) -> Quote:
        """Return the accepted terms, which may hold a named volume ID."""
        ...

    @property
    def candidate_claimed(self) -> bool:
        """Say whether another attempt is confirmed with the candidate."""
        ...


def unproven_of(candidate_id: str | None, quote: Quote) -> str | None:
    """Prefer the saved candidate; else the ID a volume create reply named."""
    terms = quote.terms
    named = terms.named_id if isinstance(terms, VolumeTerms) else None
    return candidate_id if candidate_id is not None else named


def unproven_id(attempt: Saved) -> str | None:
    """Return the ID the attempt saved without proof, if it saved one."""
    return unproven_of(attempt.candidate_id, attempt.quote)


def counted_id(attempt: Saved) -> str | None:
    """Return the unproven ID, unless another attempt is confirmed with it."""
    return None if attempt.candidate_claimed else unproven_id(attempt)
