#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_damaged_instance_reports.py
"""status shows a damaged instance price as unknown, and marks it in JSON."""

import json
from typing import TYPE_CHECKING

import pytest
from cli_damaged_records_support import damaged
from cli_report_support import Machine
from cli_report_wire import Listings
from common_render_text_support import table_rows
from damaged_rate_support import ALL, HOURLY, INBOUND, UNKNOWN, saved_rates
from destroy_records import instance
from destroy_support import site
from vast_adoption_support import row

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("sql", "names"),
    [
        (HOURLY, ["hourly_rate"]),
        (INBOUND, ["inbound_rate"]),
        (ALL, ["hourly_rate", "inbound_rate", "outbound_rate"]),
    ],
)
def test_status_shows_a_damaged_price_in_text_and_json(
    tmp_path: Path, sql: str, names: list[str]
) -> None:
    place = site(tmp_path / "s")
    label = instance(place).target.label
    root = place.access.root
    damaged(root, sql)
    before = saved_rates(root)
    listed = {**row(9, label), "start_date": 1_700_000_000.0}
    wire = Listings(rows=[listed])
    machine = Machine(tmp_path, root, place.bound.account, wire)
    done = machine.run("status", machine.config(), "--json")
    assert done.exit_code == 0, (done.stderr, done.exception)
    (terms,) = (item["terms"] for item in json.loads(done.stdout)["resources"])
    assert terms["damaged"] == names
    hourly = None if "hourly_rate" in names else "0.012345678901234567890123456789"
    inbound = None if "inbound_rate" in names else "0"
    assert (terms["hourly_rate"], terms["inbound"]["rate"]) == (hourly, inbound)
    text = machine.run("status", machine.config())
    assert text.exit_code == 0, (text.stderr, text.exception)
    (cells,) = table_rows(text.stdout, "Resources")
    accepted = UNKNOWN if hourly is None else f"{hourly}/hour USD"
    assert cells["Accepted"] == accepted
    assert saved_rates(root) == before


def test_status_of_a_sound_record_marks_nothing(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    label = instance(place).target.label
    wire = Listings(rows=[row(9, label)])
    machine = Machine(tmp_path, place.access.root, place.bound.account, wire)
    done = machine.run("status", machine.config(), "--json")
    assert done.exit_code == 0, (done.stderr, done.exception)
    (terms,) = (item["terms"] for item in json.loads(done.stdout)["resources"])
    assert "damaged" not in terms
