#!/usr/bin/env python3
# Script charge ledgers, with a log of every request they receive.
"""Every ledger answer is scripted; nothing here reaches a network or credential."""

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Final

from compute_ops.core.reports.report_billing_types import ChargeRequest
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_ledger import (
    Charge,
    ChargeLedger,
    ChargeWindow,
    LedgerCoverage,
)
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from collections.abc import Callable

    from report_inventory_support import Script

    from compute_ops.core.reports.inventory_types import InventorySource

INSTANCE: Final = ResourceKind.INSTANCE
NOW: Final = datetime(2026, 12, 21, 12, 30, tzinfo=UTC)
REQUEST: Final = ChargeRequest(now=NOW, lookback_days=7)
WINDOW: Final = REQUEST.window
EMPTY: Final = ChargeLedger(charges=(), coverage=LedgerCoverage.AVAILABLE)

type Answer = ChargeLedger | ProviderCallError
type Asked = tuple[ResourceId, ResourceKind, ChargeWindow]


def charge(
    ref: ResourceId,
    kind: ResourceKind = INSTANCE,
    *,
    amount: str = "1.50",
    record: str | None = "r1",
    ends: datetime = NOW - timedelta(hours=5),
) -> Charge:
    """Describe one USD compute charge lasting an hour."""
    return Charge(
        ref=ref,
        kind=kind,
        category="compute",
        amount=Decimal(amount),
        currency="USD",
        start=ends - timedelta(hours=1),
        end=ends,
        provider_record_id=record,
    )


@dataclass(slots=True)
class Ledgers:
    """A scripted ledger reader that logs each request and may act while outside."""

    answers: dict[tuple[ResourceId, ResourceKind], Answer] = field(default_factory=dict)
    default: Answer = EMPTY
    asked: list[Asked] = field(default_factory=list)
    during: Callable[[], object] | None = None

    def __call__(
        self, ref: ResourceId, kind: ResourceKind, window: ChargeWindow
    ) -> ChargeLedger:
        """Log the request, run the hook, then answer or raise as scripted."""
        self.asked.append((ref, kind, window))
        if self.during is not None:
            self.during()
        answer = self.answers.get((ref, kind), self.default)
        if isinstance(answer, ProviderCallError):
            raise answer
        return answer

    def natives(self) -> list[str]:
        """List the asked native IDs in a stable order."""
        return sorted(ref.native_id for ref, _, _ in self.asked)


def with_ledger(script: Script, reader: Ledgers | None) -> InventorySource:
    """Compose a script's source with, or without, a charge-reading capability."""
    return replace(script.source(), read_charges=reader)
