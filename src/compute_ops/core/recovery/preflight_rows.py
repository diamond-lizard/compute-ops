#!/usr/bin/env python3
# Run one query or build one record so that a failure stays scoped.
"""A bad facet or row becomes a gap; every readable neighbour is kept."""

from typing import TYPE_CHECKING, Protocol

from compute_ops.core.recovery.preflight_gaps import READ_ERRORS
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from compute_ops.core.recovery.preflight_gap_types import GapSection
    from compute_ops.core.recovery.preflight_gaps import Gaps

type Row = tuple[object, ...]


class Reader(Protocol):
    """The one query method a snapshot connection offers; nothing else is used."""

    def execute(self, sql: str, /) -> Iterable[Row]:
        """Start a read-only query whose rows may fail while being fetched."""
        ...


def rows_of(db: Reader, sql: str, section: GapSection, gaps: Gaps) -> list[Row]:
    """Stream every row; a failure keeps the rows already read, plus one gap."""
    rows: list[Row] = []
    try:
        for row in db.execute(sql):
            rows.append(row)  # noqa: PERF402
    except READ_ERRORS as error:
        gaps.add(section, error)
    return rows


def built[T](
    rows: Iterable[Row],
    build: Callable[[Row], T],
    section: GapSection,
    gaps: Gaps,
) -> tuple[T, ...]:
    """Build each record on its own; the first column names a failed row."""
    kept: list[T] = []
    for row in rows:
        try:
            kept.append(build(row))
        except READ_ERRORS as error:
            gaps.add(section, error, row[0] if row else None)
    return tuple(kept)


def account_for(accounts: dict[str, str], provider: str) -> str:
    """Return the bound account of a provider, or refuse the row that needs it."""
    account = accounts.get(provider)
    if account is None:
        message = "Missing account binding for a recorded provider"
        raise StateError(message)
    return account
