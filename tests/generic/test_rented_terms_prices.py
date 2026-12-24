#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rented_terms_prices.py
"""Prices match within the tolerance relative to the accepted price, exactly."""

from typing import TYPE_CHECKING

import pytest
from rented_terms_support import Reporting, warnings
from vast_rental_adapter_support import Rig

from compute_ops.core.rent_delivery_types import Status

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("accepted", "reported", "differs"),
    [
        (0.4, 0.4, False),
        (0.4, 0.400004, False),
        (0.4, 0.399996, False),
        (0.4, 0.4000041, True),
        (0.4, 0.3999959, True),
        (0.4, 0.3, True),
        (0, 0, False),
        (0, 1e-12, True),
    ],
)
def test_a_price_is_compared_within_the_tolerance(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    accepted: float,
    reported: float,
    *,
    differs: bool,
) -> None:
    wire = Reporting({"dph_total": reported, "disk_space": 64})
    wire.offers[0]["dph_total"] = accepted
    done = Rig(tmp_path, wire=wire).rent().delivery
    assert done is not None
    assert done.status is Status.READY
    assert len(warnings(capsys.readouterr().err)) == differs
    assert len(done.terms_lines()) == differs
