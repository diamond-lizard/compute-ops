#!/usr/bin/env python3
# Carry reported charges with provenance, coverage and completeness.
"""Reported charge evidence: records with provenance, coverage and completeness."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_ledger import Charge, ChargeWindow


class ChargeSource(StrEnum):
    """Which observation delivered a reported charge."""

    INCIDENTAL = "incidental"
    LEDGER = "ledger"


@dataclass(frozen=True, slots=True, kw_only=True)
class ReportedCharge:
    """One actual charge and the source that supplied it."""

    charge: Charge
    source: ChargeSource


@dataclass(frozen=True, slots=True, kw_only=True)
class ReportCharges:
    """Actual charges for one resource; never infer zero from absent records.

    ``coverage`` is only the provable interval. ``partial`` means amounts may
    be incomplete; a confirmed empty result is complete with no records.
    """

    records: tuple[ReportedCharge, ...]
    coverage: ChargeWindow | None
    partial: bool

    @property
    def complete(self) -> bool:
        """Whether the amounts are provably complete for the covered window."""
        return not self.partial and self.coverage is not None
