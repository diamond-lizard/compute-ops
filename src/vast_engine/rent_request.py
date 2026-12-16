#!/usr/bin/env python3
# Everything renting one named offer needs, decided before anything is spent.
"""The plan says what happens to the cache; the rest is how it is carried out."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from vast_engine.offer_query import Requirement
    from vast_engine.rent_terms import RentalTerms
    from vast_engine.volume_plan import VolumePlan


@dataclass(frozen=True)
class RentalRequest:
    """Everything renting one named offer needs, decided before anything is spent.

    The plan says what happens to the cache; the mount path and the exact
    accepted terms are only how that is carried out. Supplying a volume's terms
    that an intent has no use for is refused rather than ignored, since the
    operator is shown the intent and nothing else. Missing terms refuse before
    anything is recorded or sent.
    """

    offer_id: int
    image: str
    requirement: Requirement
    volume_plan: VolumePlan
    mount_path: str | None = None
    terms: RentalTerms | None = None
