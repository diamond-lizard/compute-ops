#!/usr/bin/env python3
# Name the request, refusal and result of selecting a rental before any spending.
"""Selection reads and compares only; no value here authorises a paid request."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, NoReturn

if TYPE_CHECKING:
    from compute_ops.core.state.rental import Rental
    from compute_ops.core.state.terms import Quote as Accepted
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_filters import Requirement
    from compute_ops.providers.base.provider_inventory import (
        VerificationLevel,
        VolumeInfo,
    )
    from compute_ops.providers.base.provider_quotes import Quote as Offer
    from compute_ops.providers.base.provider_quotes import VolumeQuote
    from compute_ops.providers.base.verified_account import VerifiedAccount


class Refusal(StrEnum):
    """Why a selection stopped; each one means nothing was sent or recorded."""

    INPUT = "input"
    CAPABILITY = "capability"
    ACCOUNT = "account"
    KEY_MISSING = "key_missing"
    KEY_UNCHECKED = "key_unchecked"
    QUOTE = "quote"
    VOLUME = "volume"
    CHANGED = "changed"
    STATE = "state"


class SelectionError(Exception):
    """A refusal with a machine-readable reason and an operator message."""

    def __init__(self, reason: Refusal, message: str) -> None:
        """Keep the reason available without parsing the message."""
        super().__init__(message)
        self.reason = reason


def refuse(reason: Refusal, text: str) -> NoReturn:
    """Stop the selection with a classified refusal."""
    raise SelectionError(reason, text)


@dataclass(frozen=True, slots=True, kw_only=True)
class RentalSelection:
    """What the operator named: the exact instance quote and optional volume."""

    instance: ResourceId
    need: Requirement
    image: str
    policy: Rental
    new_volume_gb: int | None = None
    volume_offer: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class VolumeChoice:
    """The volume to mount: an existing or confirmed one, or fresh capacity.

    ``offer`` and ``info`` are private snapshots, never aliases of provider data.
    """

    level: VerificationLevel
    attach: ResourceId | None
    offer: VolumeQuote | None
    terms: Accepted | None
    info: VolumeInfo | None
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Basis:
    """What a recheck is held to: the currency, the accepted volume, cosmetics."""

    currency: str
    accepted: VolumeChoice | None
    volatile: frozenset[str]


@dataclass(frozen=True, slots=True, kw_only=True)
class PreparedRental:
    """Everything an operator may accept, exactly as the provider quoted it."""

    request: RentalSelection
    policy: Rental
    observed: Stamp
    proof: VerifiedAccount
    key: str
    offer: Offer
    terms: Accepted
    volume: VolumeChoice | None
