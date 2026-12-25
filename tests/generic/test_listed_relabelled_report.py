#!/usr/bin/env python3
# Check status still shows a rental whose listed label was changed, make pytest.
"""A real rental and report; only the wire, ssh and the report time are fakes."""

import json
from typing import TYPE_CHECKING

from rented_report_support import Volumeless, rendered
from vast_rental_adapter_support import Rig

from compute_ops.core.rent_types import Status

if TYPE_CHECKING:
    from pathlib import Path

CHANGED = "renamed_by_hand"


def test_a_relabelled_rental_keeps_its_prices_and_says_so(tmp_path: Path) -> None:
    rig = Rig(tmp_path, wire=Volumeless())
    assert rig.rent().status is Status.RENTED
    assert rig.wire.record is not None
    sent = rig.wire.record["label"]
    rig.wire.record |= {"label": CHANGED, "dph_total": 0.55, "start_date": 1}
    document = json.loads(rendered(rig, as_json=True))
    (row,) = document["resources"]
    assert (row["label"], row["recorded_label"]) == (CHANGED, sent)
    assert (row["owned"], row["recorded"]) == (False, True)
    assert (row["ssh"], row["reach"]) == (None, None)
    assert row["current_rates"]["compute"]["amount"] == "0.55"
    assert row["estimate"]["rate"] == "0.4"
    assert [group["count"] for group in document["other_resources"]] == [0]
    gone = {"unrecorded_resource", "unexpected_disappearance"}
    assert not gone & {issue["type"] for issue in document["issues"]}
    text = rendered(rig, as_json=False)
    assert "0.4/hour USD" in text
    assert "0.55/hour USD" in text
    note = f"recorded with label {sent}, but now listed with label {CHANGED}"
    assert f"- {row['qualified_id']}: {note}; connection details are" in text
