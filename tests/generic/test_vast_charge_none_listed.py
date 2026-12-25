#!/usr/bin/env python3
# Check when a Vast ledger may be said to list nothing, with make pytest.
"""Only a whole read holding nothing for the resource records that fact."""

import pytest
from fake_transport import Answer, ScriptedTransport, ok, refused
from vast_ledger_fixtures import END, FIRST, START, ledger, page

from compute_ops.providers.base.provider_ledger import LedgerCoverage

OTHER = {**FIRST, "source": "volume-190"}


def _row(start: int, end: int, **changed: object) -> dict[str, object]:
    return {**FIRST, "start": start, "end": end, **changed}


def _whole(*rows: dict[str, object]) -> list[Answer]:
    return [ok(page(*rows, count=len(rows)))]


@pytest.mark.parametrize(
    "replies",
    [
        _whole(),
        _whole(OTHER, {**OTHER, "currency": None}),
        _whole(_row(START - 10, START - 10), _row(END, END + 10)),
    ],
    ids=["empty", "only-others", "own-outside-window"],
)
def test_a_whole_read_with_nothing_here_says_none_listed(
    replies: list[Answer],
) -> None:
    found = ledger(ScriptedTransport(replies))
    assert (found.coverage, found.charges) == (LedgerCoverage.UNAVAILABLE, ())
    assert found.none_listed is True


@pytest.mark.parametrize(
    "replies",
    [
        _whole(_row(START - 10, START + 10)),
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


def test_a_failed_request_does_not_say_none_listed() -> None:
    found = ledger(ScriptedTransport([refused(403, "forbidden", "read denied")]))
    assert (found.coverage, found.none_listed) == (LedgerCoverage.FAILED, False)
