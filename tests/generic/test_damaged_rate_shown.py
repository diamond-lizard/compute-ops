#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_damaged_rate_shown.py
"""An unknown accepted price is named, and never compared with a reported one."""

from dataclasses import replace
from decimal import Decimal

from attempt_support import COMPUTE
from damaged_rate_support import UNKNOWN

from compute_ops.core.adoption_charges import accepted
from compute_ops.core.reported_terms import ReportedTerms
from compute_ops.core.state.adoption_lookup import Candidate, Disposition
from compute_ops.core.state.terms import Quote
from compute_ops.core.terms_comparison import TermsComparison
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_rates import PublishedRate


def test_adoption_names_the_damaged_rate() -> None:
    quote = Quote("offer:001", "USD", replace(COMPUTE, hourly_rate=None))
    found = Candidate(Disposition.RETAINED_INSTANCE, "a" * 32, (), quote)
    assert accepted(found).startswith(f"compute {UNKNOWN}; inbound 0 USD/GB; ")


def test_an_unknown_accepted_price_is_said_not_to_be_compared() -> None:
    price = PublishedRate(amount=Decimal(1), currency="USD", unit="hour")
    reported = ReportedTerms(price, Decimal(64))
    compared = TermsComparison(
        instance=ResourceId("vast", "9"),
        command="compute-ops",
        currency="USD",
        hourly=None,
        disk_gb=64,
        reported=reported,
    )
    assert compared.lines(destroyable=True) == [
        "Instance vast:9: the hourly price was not compared with the accepted terms."
    ]
