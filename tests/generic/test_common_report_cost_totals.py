#!/usr/bin/env python3
# Check comparable monthly storage totals and their partial marks.
"""Monthly totals add only comparable projections and disclose what is missing."""

from decimal import Decimal
from typing import TYPE_CHECKING

from common_cost_rows import with_storage_rate
from common_cost_support import rate, storage_quote, transfer_quote
from common_render_facts import NOW
from common_render_rows import foreign, instance_row, unrecorded, volume_row

from compute_ops.core.reports.report_cost_types import Basis
from compute_ops.core.reports.report_costs import row_costs, storage_totals

if TYPE_CHECKING:
    from compute_ops.core.reports.report_cost_rows import CostTotal
    from compute_ops.core.reports.report_types import ReportRow


def totals(*rows: ReportRow) -> tuple[CostTotal, ...]:
    """Total the monthly storage projections of the given rows at the report time."""
    return storage_totals(row_costs(row, NOW) for row in rows)


def sized(
    native: str, size: int | None, accepted: str | None, current: str | None
) -> ReportRow:
    """Build a recorded volume with optional accepted and current monthly rates."""
    quote = None if accepted is None else storage_quote(accepted)
    row = volume_row(native, quote=quote, size=size)
    if current is None:
        return row
    return with_storage_rate(row, rate(current, "GB/month"))


def test_totals_never_mix_bases_and_mark_unknown_sizes_partial() -> None:
    rows = (
        sized("1", 10, "0.2", "0.3"),
        sized("2", 5, "0.2", None),
        sized("3", None, "0.2", "0.3"),
        foreign(sized("4", 10, "0.2", "0.3")),
        unrecorded(sized("5", 10, "0.2", "0.3")),
        instance_row(quote=transfer_quote("0.1", "0.5")),
    )
    found = {(t.basis, t.currency): t for t in totals(*rows)}
    accepted = found[(Basis.ACCEPTED_STORAGE, "USD")]
    current = found[(Basis.CURRENT_STORAGE, "USD")]
    assert (accepted.amount, accepted.included, accepted.missing) == (Decimal(3), 2, 1)
    assert (current.amount, current.included, current.missing) == (Decimal(3), 1, 2)
    assert accepted.partial
    assert len(found) == 2


def test_totals_keep_currencies_apart_and_complete_ones_are_not_partial() -> None:
    other = with_storage_rate(sized("2", 10, None, None), rate("1", "GB/month", "EUR"))
    rows = (sized("1", 10, None, "0.3"), other)
    found = {(t.basis, t.currency): t for t in totals(*rows)}
    assert set(found) == {
        (Basis.CURRENT_STORAGE, "USD"),
        (Basis.CURRENT_STORAGE, "EUR"),
    }
    assert found[(Basis.CURRENT_STORAGE, "EUR")].amount == 10
    assert found[(Basis.CURRENT_STORAGE, "EUR")].missing == 1


def test_no_evidence_gives_no_total_rather_than_a_zero() -> None:
    rows = (sized("1", None, "0.2", "0.3"), sized("2", 10, None, None))
    assert totals(*rows) == ()
    assert totals(instance_row(quote=transfer_quote("0.1", "0.5"))) == ()
