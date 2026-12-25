#!/usr/bin/env python3
# Project listed provider rows into report rows and per-provider foreign counts.
"""Ownership is the label, a record is the ID; neither implies the other."""

from dataclasses import fields, replace
from typing import TYPE_CHECKING

from compute_ops.core.labels import parse_label
from compute_ops.core.reports.inventory_results import Coverage
from compute_ops.core.reports.report_recovery_types import (
    RecoveryRow,
    ResourceHistory,
)
from compute_ops.core.reports.report_types import ForeignRows, ReportRow
from compute_ops.core.reports.resource_keys import key_of, kinds

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

    from compute_ops.core.reports.inventory_results import (
        AccountInventory,
        ProviderInventory,
    )
    from compute_ops.core.reports.report_saved_pin import SavedEndpoint
    from compute_ops.core.reports.resource_keys import Key
    from compute_ops.core.state.resources import Resource

_USABLE = (Coverage.COMPLETE, Coverage.PARTIAL)
_GAPS = (Coverage.PARTIAL, Coverage.FAILED)


def records_by_key(inventory: AccountInventory) -> dict[Key, Resource]:
    """Index local records by provider, kind and native ID."""
    return {
        key_of(item.target.identity, item.target.kind): item
        for item in inventory.evidence.inventory.resources
    }


def listed(provider: ProviderInventory) -> bool:
    """Whether any kind of this provider produced observed rows or a true empty."""
    return any(result.coverage in _USABLE for _, result in kinds(provider))


def provider_rows(
    provider: ProviderInventory, prefix: str, records: Mapping[Key, Resource]
) -> Iterator[ReportRow]:
    """Yield every observed row of one provider, in listing order."""
    for kind, result in kinds(provider):
        for seen in result.rows:
            record = records.get(key_of(seen.ref, kind))
            label = seen.label
            owned = label is not None and parse_label(prefix, label) is not None
            yield ReportRow(
                kind, seen.ref, label, owned, record is not None, seen, record
            )


def foreign_rows(
    provider: ProviderInventory, rows: tuple[ReportRow, ...], *, show_all: bool
) -> ForeignRows | None:
    """Count rows neither owned nor recorded; a failed provider has no count."""
    if not listed(provider):
        return None
    others = tuple(row for row in rows if not (row.owned or row.recorded))
    partial = any(result.coverage in _GAPS for _, result in kinds(provider))
    return ForeignRows(provider.name, len(others), partial, others if show_all else ())


def promoted(
    row: ReportRow,
    *,
    saved: SavedEndpoint | None = None,
    history: ResourceHistory | None = None,
) -> ReportRow:
    """Add facts to a row, keeping any it already holds; no facts, no change."""
    if isinstance(row, RecoveryRow):
        return replace(
            row,
            saved=row.saved if saved is None else saved,
            history=row.history if history is None else history,
        )
    if saved is None and history is None:
        return row
    plain = {f.name: getattr(row, f.name) for f in fields(ReportRow)}
    return RecoveryRow(**plain, saved=saved, history=history)


def saved_of(row: ReportRow) -> SavedEndpoint | None:
    """Return the row's saved restored endpoint, if it has one."""
    return row.saved if isinstance(row, RecoveryRow) else None


def history_of(row: ReportRow) -> ResourceHistory | None:
    """Return the row's provenance and retention facts, if it has any."""
    return row.history if isinstance(row, RecoveryRow) else None
