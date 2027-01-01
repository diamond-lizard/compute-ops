#!/usr/bin/env python3
# Check when a Vast ledger may be said to list nothing, with make pytest.
"""Only a whole read holding nothing for the resource records that fact."""

import pytest
from fake_transport import Answer, ScriptedTransport, ok, refused
from vast_ledger_fixtures import DAY, DAYS, END, FIRST, START, ledger, page

from compute_ops.providers.base.provider_ledger import LedgerCoverage

OTHER = {**FIRST, "source": "volume-190"}


def _row(start: int, end: int) -> dict[str, object]:
    return {**FIRST, "start": start, "end": end}


def _whole(*rows: dict[str, object]) -> list[Answer]:
    return [ok(page(*rows, count=len(rows)))]


@pytest.mark.parametrize(
    "replies",
    [_whole(), _whole(OTHER, {**OTHER, "currency": None})],
    ids=["empty", "only-others"],
)
def test_a_whole_read_with_nothing_here_says_none_listed(
    replies: list[Answer],
) -> None:
    found = ledger(ScriptedTransport(replies))
    assert (found.coverage, found.charges) == (LedgerCoverage.UNAVAILABLE, ())
    assert (found.none_listed, found.covered) == (True, DAYS)


@pytest.mark.parametrize(
    "replies",
    [
        _whole(_row(START - DAY, START)),
        _whole(_row(END + DAY, END + DAY)),
        _whole({**FIRST, "currency": None}),
        _whole({**OTHER, "source": None}),
        _whole({**OTHER, "source": 19}),
        _whole(FIRST, {**FIRST, "amount": 10}),
        _whole(FIRST),
        [ok(page(OTHER, count=2))],
        [ok(page(count=1))],
    ],
    ids=[
        "straddling",
        "outside-the-days",
        "unreadable",
        "missing-source",
        "invalid-source",
        "conflicting",
        "listed",
        "short-of-total",
        "broken-empty",
    ],
)
def test_a_doubtful_or_listed_ledger_does_not_say_none_listed(
    replies: list[Answer],
) -> None:
    assert ledger(ScriptedTransport(replies)).none_listed is False


def test_a_failed_request_claims_neither_an_empty_list_nor_coverage() -> None:
    found = ledger(ScriptedTransport([refused(403, "forbidden", "read denied")]))
    assert (found.coverage, found.none_listed) == (LedgerCoverage.FAILED, False)
    assert found.covered is None
