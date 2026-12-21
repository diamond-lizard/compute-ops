#!/usr/bin/env python3
# Read dispatched volume deletes whose effect is still unresolved.
"""The predicate of the reattach exclusion: dispatched, effect unresolved."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.recovery.preflight_gap_types import GapReason, GapSection
from compute_ops.core.recovery.preflight_rows import Row, built, rows_of
from compute_ops.core.recovery.preflight_types import DeleteExposure
from compute_ops.core.state.values import checked_integer
from compute_ops.providers.base.identity import ResourceId, nonempty_text

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.recovery.preflight_gaps import Gaps

_DELETES: Final = (
    "SELECT t.delete_id, d.provider, d.native_id, t.ordinal FROM delete_try t "
    "JOIN deletion d USING (delete_id) WHERE d.kind = 'volume' "
    "AND t.effect_resolved_at IS NULL "
    "ORDER BY d.provider, d.native_id, t.delete_id, t.ordinal"
)


def read_deletes(
    db: sqlite3.Connection, accounts: dict[str, str], gaps: Gaps
) -> tuple[DeleteExposure, ...]:
    """Read every unresolved dispatched volume delete, retired or not.

    A delete whose provider has no binding keeps its identity and debit with
    no account and one gap; it is never dropped.
    """

    def build(row: Row) -> DeleteExposure:
        provider = nonempty_text(row[1], "provider")
        account = accounts.get(provider)
        found = DeleteExposure(
            account=account,
            identity=ResourceId(provider, nonempty_text(row[2], "native ID")),
            delete_id=nonempty_text(row[0], "delete ID"),
            ordinal=checked_integer(row[3], minimum=1),
        )
        if account is None:
            gaps.note(GapSection.DELETES, GapReason.INVALID, row[0])
        return found

    rows = rows_of(db, _DELETES, GapSection.DELETES, gaps)
    return built(rows, build, GapSection.DELETES, gaps)
