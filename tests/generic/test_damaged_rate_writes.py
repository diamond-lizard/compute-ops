#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_damaged_rate_writes.py
"""An unknown instance rate is refused where accepted terms are saved."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import COMPUTE, POLICY, prepared
from state_support import ACCOUNT, new_id, staged

from compute_ops.core.state.database import change
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.terms import Applicability, Bandwidth, Quote

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.terms import InstanceTerms


@pytest.mark.parametrize(
    "unknown",
    [
        replace(COMPUTE, hourly_rate=None),
        replace(COMPUTE, inbound=Bandwidth(Applicability.PUBLISHED, unit="GB")),
    ],
    ids=["hourly", "inbound"],
)
def test_an_unknown_rate_is_never_written(
    tmp_path: Path, unknown: InstanceTerms
) -> None:
    path, owner, first = staged(tmp_path)
    quote = Quote("offer:001", "USD", unknown)
    with (
        pytest.raises(ValueError, match="Missing"),
        change(path, owner, first, ACCOUNT) as db,
    ):
        start_rental(new_id(db), ACCOUNT, POLICY, prepared(quote), 1)
