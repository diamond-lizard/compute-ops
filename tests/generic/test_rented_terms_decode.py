#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rented_terms_decode.py
"""A value that cannot be read is absent, and never stops the read."""

from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from rented_terms_support import NAMED, NO_DISK, NO_PRICE, Reporting
from vast_rental_adapter_support import Rig

from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.reported_terms import ReportedTerms
from compute_ops.providers.vast.reported_terms import reported_terms

if TYPE_CHECKING:
    from pathlib import Path

WIRE: list[object] = [True, False, "0.4", None, -1, -0.5, [64], {"value": 64}]


@pytest.mark.parametrize(
    "value",
    [*WIRE, Decimal("NaN"), Decimal("Infinity"), float("nan"), float("-inf")],
)
def test_an_unreadable_value_is_absent(value: object) -> None:
    record = {"dph_total": value, "disk_space": value}
    assert reported_terms(record) == ReportedTerms()


@pytest.mark.parametrize("value", WIRE)
def test_a_rental_reporting_an_unreadable_value_is_still_ready(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], value: object
) -> None:
    wire = Reporting({"dph_total": value, "disk_space": value})
    done = Rig(tmp_path, wire=wire).rent().delivery
    assert done is not None
    assert done.status is Status.READY
    assert done.terms_lines() == [NO_PRICE, NO_DISK]
    assert NAMED not in capsys.readouterr().err
