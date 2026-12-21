#!/usr/bin/env python3
# Exercise declared ledger coverage against the request offline.
"""Declared ledger coverage is intersected with the request, never widened."""

import pytest
from charge_evidence_fixtures import WINDOW, evidence, hour, ledger

from compute_ops.providers.base.provider_ledger import ChargeWindow, LedgerCoverage

LATE = ChargeWindow(start=hour(6), end=hour(30))
EARLY = ChargeWindow(start=hour(0), end=hour(6))
A, P, F, U = (
    LedgerCoverage.AVAILABLE,
    LedgerCoverage.PARTIAL,
    LedgerCoverage.FAILED,
    LedgerCoverage.UNAVAILABLE,
)


@pytest.mark.parametrize(
    ("state", "covered", "expected", "partial"),
    [
        (A, None, WINDOW, False),
        (A, LATE, ChargeWindow(start=hour(6), end=hour(24)), True),
        (P, LATE, ChargeWindow(start=hour(6), end=hour(24)), True),
        (F, EARLY, EARLY, True),
        (P, None, None, True),
        (U, None, None, True),
    ],
)
def test_coverage_never_claims_more_than_was_proven(
    state: LedgerCoverage,
    covered: ChargeWindow | None,
    expected: ChargeWindow | None,
    *,
    partial: bool,
) -> None:
    result = evidence(found=ledger(coverage=state, covered=covered))
    assert result is not None
    assert result.partial is partial
    assert result.coverage == expected


def test_covered_outside_the_request_leaves_no_proven_interval() -> None:
    outside = ChargeWindow(start=hour(24), end=hour(48))
    result = evidence(found=ledger(coverage=A, covered=outside))
    assert result is not None
    assert result.coverage is None
    assert result.partial
