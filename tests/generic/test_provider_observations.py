"""An inventory lookup must actually rule out competing matches."""

from decimal import Decimal
from functools import partial
from operator import itemgetter

import pytest

from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
    LookupResult,
    Unlabelled,
    observe_label,
)
from compute_ops.providers.base.provider_rates import PublishedRate


def test_only_an_exact_label_matches() -> None:
    strict = partial(observe_label, label="tool", label_of=str, unlabelled_id=None)
    assert strict(["tool_suffix", "tool"], complete=True) == ExactMatch("tool")
    assert strict(["tool_suffix"], complete=True) == CompleteNegative()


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
    found = observe_label(
        labels, "tool", lambda x: x, complete=complete, unlabelled_id=None
    )
    assert found is expected


@pytest.mark.parametrize(
    ("labels", "expected"),
    [
        (["tool", None], ExactMatch((0, "tool"))),
        ([None, "tool", None], ExactMatch((1, "tool"))),
        (["other", None, None], Unlabelled(("1", "2"))),
        (["tool", None, "tool"], Inconclusive.AMBIGUOUS_MATCH),
        (["other"], CompleteNegative()),
    ],
)
def test_an_instance_match_stands_beside_unlabelled_rows(
    labels: list[str | None], expected: object
) -> None:
    found = observe_label(
        list(enumerate(labels)),
        "tool",
        itemgetter(1),
        complete=True,
        unlabelled_id=lambda row: str(row[0]),
    )
    assert found == expected


@pytest.mark.parametrize(
    "amount", [Decimal("NaN"), Decimal("Infinity"), Decimal("-0.01")]
)
def test_invalid_published_amounts_are_refused(amount: Decimal) -> None:
    with pytest.raises(ValueError, match="finite nonnegative"):
        PublishedRate(amount=amount, currency="USD", unit="hour")
