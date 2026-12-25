#!/usr/bin/env python3
# Check a status report shows Vast's price beside the accepted one, make pytest.
"""A real rental and report; only the wire, ssh and the report time are fakes."""

import json
from typing import TYPE_CHECKING

from rent_lifecycle_support import rows
from rented_report_support import Volumeless, rendered
from vast_rental_adapter_support import Rig

from compute_ops.core.rent_types import Status

if TYPE_CHECKING:
    from pathlib import Path

ACCEPTED = "SELECT hourly_rate FROM instance_terms"


def test_the_current_price_replaces_neither_the_accepted_one_nor_its_estimate(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path, wire=Volumeless())
    assert rig.rent().status is Status.RENTED
    assert rig.wire.record is not None
    rig.wire.record |= {"dph_total": 0.55, "start_date": 1}
    (row,) = json.loads(rendered(rig, as_json=True))["resources"]
    assert row["current_rates"]["compute"]["amount"] == "0.55"
    estimate = row["estimate"]
    assert (estimate["rate"], estimate["basis"]) == ("0.4", "accepted_hourly_rate")
    assert estimate["scope"] == "instance with its disk; transfer and volumes excluded"
    text = rendered(rig, as_json=False)
    assert "0.55/hour USD" in text
    assert rows(rig.access.root, ACCEPTED) == [("0.4",)]
