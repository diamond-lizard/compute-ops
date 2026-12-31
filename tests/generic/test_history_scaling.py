#!/usr/bin/env python3
# Check archive transfer work with make pytest, independently of wall-clock time.
"""Resolving deferred references must not rescan every earlier attempt."""

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from attempt_support import FRESH, INSTANCE, POLICY, VOLUME, prepared
from state_support import ACCOUNT, new_id, staged

from compute_ops.core.state.connections import connection
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.history import archive, archived_at
from compute_ops.core.state.rejections import Rejection, reject
from compute_ops.core.state.retry import retry_wait
from compute_ops.core.state.transactions import stamp, transaction

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path

    from compute_ops.core.state.rental import Rental
    from compute_ops.core.state.terms import Quote

_BATCH: Final = 256


def _terminal(db: sqlite3.Connection, policy: Rental, quote: Quote, size: int) -> str:
    """Batch fixture setup in one write, without a sync per simulated refusal."""
    with transaction(db, stamp(db)):
        rental = replace(policy, create_limit=size)
        attempt = start_rental(new_id(db), ACCOUNT, rental, prepared(quote), 1)
        for ordinal in range(1, size):
            key = attempt.attempt_id
            window = reject(db, ACCOUNT, key, Rejection.RATE_LIMIT, ordinal * 2)
            assert window is not None
            again = (window, prepared(quote))
            retry = retry_wait(db, ACCOUNT, key, again, ordinal * 2 + 1)
            assert retry is not None
            attempt = retry
        reject(db, ACCOUNT, attempt.attempt_id, Rejection.REFUSED, size * 2)
    return attempt.op_id


def _transfer_work(db: sqlite3.Connection, policy: Rental, quote: Quote) -> int:
    """Count SQLite VM instructions only during a single-attempt transfer."""
    op_id = _terminal(db, policy, quote, 1)
    expected = stamp(db)
    steps = 0

    def tick() -> int:
        nonlocal steps
        steps += 1
        return 0

    db.set_progress_handler(tick, 1)
    try:
        archive(db, expected, op_id, 3)
    finally:
        db.set_progress_handler(None, 0)
    assert archived_at(db, op_id) == 3
    assert steps > 0
    return steps


def test_transfer_work_stays_bounded_as_history_grows(tmp_path: Path) -> None:
    path, owner, _ = staged(tmp_path)
    cases = ((POLICY, INSTANCE), (FRESH, VOLUME))
    with connection(path, owner) as db:
        baseline = [_transfer_work(db, policy, quote) for policy, quote in cases]
        for policy, quote in cases:
            op_id = _terminal(db, policy, quote, _BATCH)
            archive(db, stamp(db), op_id, _BATCH * 2 + 1)
        rows = db.execute("SELECT count(*) FROM history_attempt").fetchone()
        assert rows == (len(cases) * (_BATCH + 1),)
        for (policy, quote), small in zip(cases, baseline, strict=True):
            large = _transfer_work(db, policy, quote)
            # Allow planner variation, but not a scan of the 512 unrelated rows.
            assert large <= small + small // 2, quote.kind
