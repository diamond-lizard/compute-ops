#!/usr/bin/env python3
# Exercise the durable decimal representation with make pytest.
"""Storage must distinguish a zero rate from missing or invalid financial terms."""

from decimal import Decimal, localcontext

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from compute_ops.core.state.values import decode_amount, encode_amount


@settings(max_examples=80, derandomize=True)
@given(
    coefficient=st.integers(min_value=0, max_value=10**50),
    power=st.integers(-80, 20),
)
def test_round_trip_ignores_context_precision(coefficient: int, power: int) -> None:
    amount = Decimal(f"{coefficient}e{power}")
    with localcontext(prec=3):
        text = encode_amount(amount)
        assert text is not None
        assert decode_amount(text) == amount
        assert "e" not in text.lower()
        assert "." not in text or not text.endswith("0")


def test_unknown_and_zero_are_not_interchangeable() -> None:
    assert encode_amount(None) is None
    assert decode_amount(None) is None
    assert encode_amount(Decimal("-0.000")) == "0"
    assert decode_amount("0") == Decimal(0)


@pytest.mark.parametrize(
    ("amount", "text"),
    [
        ("1.2000E+3", "1200"),
        ("10.01000", "10.01"),
        ("1e-400", "0." + "0" * 399 + "1"),
    ],
)
def test_exact_fixed_point_spelling(amount: str, text: str) -> None:
    assert encode_amount(Decimal(amount)) == text
    assert decode_amount(text) == Decimal(amount)


@pytest.mark.parametrize("value", [False, 1, 0.1, b"0"])
def test_reject_implicit_number_conversion(value: object) -> None:
    with pytest.raises(TypeError, match="Decimal"):
        encode_amount(value)
    with pytest.raises(TypeError, match="text"):
        decode_amount(value)


def test_text_is_only_accepted_when_reading_storage() -> None:
    with pytest.raises(TypeError, match="Decimal"):
        encode_amount("1.25")
    assert decode_amount("1.25") == Decimal("1.25")


@pytest.mark.parametrize("value", ["NaN", "sNaN", "Infinity", "-Infinity", "-0.01"])
def test_reject_invalid_rates(value: str) -> None:
    with pytest.raises(ValueError, match="finite nonnegative"):
        encode_amount(Decimal(value))


@pytest.mark.parametrize("value", ["1e1000001", "1e-1000001"])
def test_reject_excessive_fixed_point_expansion(value: str) -> None:
    with pytest.raises(ValueError, match="exponent"):
        encode_amount(Decimal(value))


@pytest.mark.parametrize("text", ["", "-0", "01", "1.0", "1E3", " 1", "NaN", "1."])
def test_reject_noncanonical_storage(text: str) -> None:
    with pytest.raises(ValueError, match="canonical"):
        decode_amount(text)
