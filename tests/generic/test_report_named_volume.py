#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_report_named_volume.py
"""An unresolved volume creation reports the ID its create reply named."""

from decimal import Decimal

import pytest

from compute_ops.core.reports.operation_issue_items import creation
from compute_ops.core.state.attempts import Attempt, AttemptStatus
from compute_ops.core.state.terms import Quote, VolumeTerms
from compute_ops.providers.base.identity import ResourceId


def attempt(named: str | None, candidate: str | None = None) -> Attempt:
    """Build an unclear volume attempt as the state would read it."""
    terms = VolumeTerms(8, Decimal("0.09"), Decimal("0.001"), 20, named_id=named)
    return Attempt(
        "a1",
        "op1",
        "vast",
        "compute_ops_" + "a" * 32,
        AttemptStatus.UNCLEAR,
        Quote("capacity:01", "USD", terms),
        candidate,
        None,
    )


@pytest.mark.parametrize(
    ("named", "candidate", "expected"),
    [("77", None, "77"), (None, None, None), ("77", "78", "78"), (None, "78", "78")],
)
def test_the_issue_names_the_saved_unproven_id(
    named: str | None, candidate: str | None, expected: str | None
) -> None:
    ref = creation(attempt(named, candidate), "lookup").ref
    assert ref == (None if expected is None else ResourceId("vast", expected))
