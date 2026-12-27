#!/usr/bin/env python3
# Collect what one rental's startup reads report, and warn of a difference at once.
"""The first readable value of each field settles it; nothing is stored."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, cast

from compute_ops.core.reported_terms import ReportedTerms
from compute_ops.core.terms_comparison import TermsComparison

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.state.terms import InstanceTerms, Quote
    from compute_ops.providers.base.identity import ResourceId


@dataclass(slots=True)
class TermsCheck:
    """The comparison of one new instance, filled in as its reads arrive."""

    comparison: TermsComparison
    warn: Callable[[str], None]

    def __call__(self, reported: ReportedTerms) -> None:
        """Settle what was still unknown and warn of each new difference."""
        before = self.comparison
        held = before.reported
        settled = ReportedTerms(
            reported.hourly if held.hourly is None else held.hourly,
            reported.disk_gb if held.disk_gb is None else held.disk_gb,
        )
        self.comparison = after = replace(before, reported=settled)
        known = before.differences()
        for found in [x for x in after.differences() if x not in known]:
            self.warn(after.warning(found, destroyable=True))


def terms_check(
    accepted: Quote, instance: ResourceId, command: str, warn: Callable[[str], None]
) -> TermsCheck:
    """Start the check of a created instance against its attempt's accepted quote."""
    terms = cast("InstanceTerms", accepted.terms)  # an instance attempt's quote
    start = TermsComparison(
        instance=instance,
        command=command,
        currency=accepted.currency,
        hourly=terms.hourly_rate,
        disk_gb=terms.disk_gb,
    )
    return TermsCheck(start, warn)
