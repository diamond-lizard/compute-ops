#!/usr/bin/env python3
# Imported by the create attempt types: a create acknowledged but naming no ID.
"""Carries the provider's reply for the operator alone."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Unidentified:
    """The provider acknowledged the create but named no resource.

    ``shown`` is the provider's reply, for the operator's eyes only: it may hold
    a secret and is neither compared nor written in a repr.
    """

    shown: str | None = field(default=None, compare=False, repr=False)
