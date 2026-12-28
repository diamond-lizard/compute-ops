#!/usr/bin/env python3
# Imported by rental selection to hold a recheck to what was accepted.
"""A plain value; it reads and compares nothing."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.core.rental_selection_types import VolumeChoice


@dataclass(frozen=True, slots=True)
class Basis:
    """What a recheck is held to: the currency, the accepted volume, cosmetics."""

    currency: str
    accepted: VolumeChoice | None
    volatile: frozenset[str]
