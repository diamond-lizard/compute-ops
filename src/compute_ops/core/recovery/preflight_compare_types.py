#!/usr/bin/env python3
# Describe single losses a replacement would cause; imported, never run.
"""One value per lost fact; nothing here grants or waives anything."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.core.recovery.preflight_types import (
        CreateExposure,
        DeleteExposure,
    )


class Field(StrEnum):
    """The evidence of a protected create that differs in the incoming state."""

    ACCOUNT = "account"
    PROVIDER = "provider"
    OPERATION = "operation"
    KIND = "kind"
    LABEL = "label"
    OFFER = "offer"
    TERMS = "terms"
    DISCOVERY = "discovery"
    STATUS = "status"
    VOLUME_LINK = "volume_link"
    RECORD = "record"


@dataclass(frozen=True, slots=True, kw_only=True)
class LostCreate:
    """An outgoing unresolved or never seen create the snapshot does not preserve.

    found is None if no incoming attempt has the same local ID; else it is the
    conflicting one and differs lists every disagreeing field. forgotten marks
    a never seen instance whose record the operator had already forgotten.
    """

    old: CreateExposure
    found: CreateExposure | None
    differs: tuple[Field, ...]
    forgotten: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class LostDelete:
    """A volume delete whose reattach exclusion would be lost.

    incoming_account is None if the snapshot binds no account for the provider.
    """

    old: DeleteExposure
    incoming_account: str | None


@dataclass(frozen=True, slots=True, kw_only=True)
class AccountTransition:
    """A known account change for one provider."""

    provider: str
    outgoing: str
    incoming: str
