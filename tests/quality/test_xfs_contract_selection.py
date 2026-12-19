"""Reject manifest inputs that could replace complete XFS coverage."""

import pytest
from xfs_contract_selection import contract_selectors

_BASE = "tests/test_base.py"
_PIN = "tests/test_pin.py"
_EXACT = f"{_PIN}::test_reviewed[True]"


@pytest.mark.parametrize(
    ("exact", "reason"),
    [
        ((_EXACT, _EXACT), "Duplicate"),
        ((_BASE + "::test_first",), "overlaps"),
        ((_PIN,), "Not an exact"),
        (("-k",), "Not an exact"),
    ],
)
def test_invalid_exact_selector_cannot_replace_baseline(
    exact: tuple[str, ...],
    reason: str,
) -> None:
    with pytest.raises(ValueError, match=reason):
        contract_selectors((_BASE,), exact)
