#!/usr/bin/env python3
# Stand in where a wait must be told whom to give the reported terms to.
"""For tests with no accepted terms to compare them with."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.core.reported_terms import ReportedTerms


def unheeded(_reported: ReportedTerms) -> None:
    """Ignore what a read reported."""
