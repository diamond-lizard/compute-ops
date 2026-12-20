#!/usr/bin/env python3
# Hold the exact quotes and limits a rental is accepted under, and check them.
"""Terms are explicit inputs: nothing here derives a price from a float."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.native_ids import native_text
from compute_ops.core.state.terms import InstanceTerms, Quote, VolumeTerms

if TYPE_CHECKING:
    from compute_ops.core.state.rental import MountLevel
    from compute_ops.providers.vast.offer_query import Requirement
    from compute_ops.providers.vast.offers import Offer

NOT_FOR_DISK: Final = "the instance terms are not for the disk requested"
NOT_FOR_OFFER: Final = "the instance terms are for a different offer"
NOT_VOLUME: Final = "the volume terms are not volume terms"
MISSING: Final = "no accepted terms were supplied"


class RentalTermsError(Exception):
    """Raised when exact accepted terms are missing or disagree with the offer."""

    def __init__(self, reason: str) -> None:
        """Record why the terms cannot be acted on."""
        self.reason = reason
        message = f"{reason}. Nothing has been rented: exact terms are required"
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class RentalSettings:
    """Limits and mount evidence accepted before spending; none are defaulted."""

    create_limit: int
    cleanup_limit: int
    cleanup_wait_s: int
    readiness_timeout_s: int
    mount_level: MountLevel
    mount_timeout_s: int


@dataclass(frozen=True, slots=True)
class RentalTerms:
    """The exact quotes and settings a rental is accepted under."""

    instance: Quote
    volume: Quote | None
    settings: RentalSettings


def check_terms(
    terms: RentalTerms, offer: Offer, requirement: Requirement
) -> InstanceTerms:
    """Refuse terms not for this offer, disk and fresh volume; return the rates."""
    quoted = terms.instance.terms
    if not isinstance(quoted, InstanceTerms) or quoted.disk_gb != requirement.disk_gb:
        raise RentalTermsError(NOT_FOR_DISK)
    if terms.instance.handle != native_text(offer.offer_id):
        raise RentalTermsError(NOT_FOR_OFFER)
    if terms.volume is not None:
        volume_gb(terms.volume)
    return quoted


def volume_terms(quote: Quote) -> VolumeTerms:
    """Return the accepted volume terms, refusing a quote that is not for a volume."""
    if not isinstance(quote.terms, VolumeTerms):
        raise RentalTermsError(NOT_VOLUME)
    return quote.terms


def volume_gb(quote: Quote) -> int:
    """Return the size the accepted volume terms were quoted for."""
    return volume_terms(quote).requested_gb
