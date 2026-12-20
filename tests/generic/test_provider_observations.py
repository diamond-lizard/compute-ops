"""An inventory lookup must actually rule out competing matches."""

from decimal import Decimal

import pytest

from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
    LookupResult,
    observe_label,
)
from compute_ops.providers.base.provider_rates import PublishedRate


def test_only_an_exact_label_matches() -> None:
    result = observe_label(["tool_suffix", "tool"], "tool", lambda x: x, complete=True)
    assert result == ExactMatch("tool")
    assert observe_label(["tool_suffix"], "tool", lambda x: x, complete=True) == (
        CompleteNegative()
    )


@pytest.mark.parametrize(
    ("labels", "complete", "expected"),
    [
        ([], False, Inconclusive.INCOMPLETE_INVENTORY),
        (["tool"], False, Inconclusive.INCOMPLETE_INVENTORY),
        ([None], True, Inconclusive.LABELS_UNAVAILABLE),
        (["tool", None], True, Inconclusive.LABELS_UNAVAILABLE),
        (["tool", "tool"], True, Inconclusive.AMBIGUOUS_MATCH),
    ],
)
def test_inconclusive_inventory_cannot_prove_absence_or_uniqueness(
    labels: list[str | None], *, complete: bool, expected: LookupResult[str | None]
) -> None:
    assert observe_label(labels, "tool", lambda x: x, complete=complete) is expected


@pytest.mark.parametrize(
    "amount", [Decimal("NaN"), Decimal("Infinity"), Decimal("-0.01")]
)
def test_invalid_published_amounts_are_refused(amount: Decimal) -> None:
    with pytest.raises(ValueError, match="finite nonnegative"):
        PublishedRate(amount=amount, currency="USD", unit="hour")
