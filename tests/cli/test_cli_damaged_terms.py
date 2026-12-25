#!/usr/bin/env python3
# Check that unreadable or missing accepted terms are refused plainly.
"""Real commands and damaged rows; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

import pytest
from cli_damaged_records_support import damaged, refusal, value
from cli_resource_action_destroy_support import DESTROY, DESTROY_VOLUME, desk
from destroy_answers import EMPTY
from destroy_records import fresh_rental, instance
from destroy_support import site

from compute_ops.cli.resource_action_forget import forget_command

if TYPE_CHECKING:
    from pathlib import Path

ATTEMPT = "SELECT attempt_id FROM attempt WHERE kind = "
CONSOLE = "Check it in the Vast console, and destroy it there"


@pytest.mark.parametrize("column", ["hourly_rate", "inbound_rate"])
def test_destroy_instance_refuses_an_unreadable_amount(
    tmp_path: Path, column: str
) -> None:
    place = site(tmp_path / "s")
    instance(place, unseen=True)
    root = place.access.root
    attempt = value(root, ATTEMPT + "'instance'")
    damaged(root, f"UPDATE instance_terms SET {column} = 'x'")  # noqa: S608
    said = refusal(desk(place, tmp_path), DESTROY, "vast:9", "--yes")
    assert f"creation attempt {attempt} cannot be read" in said
    assert "The instance vast:9 may still exist and be billing" in said
    assert CONSOLE in said
    assert "destroy-instance" not in said
    assert "forget" not in said


@pytest.mark.parametrize("column", ["hourly_rate", "inbound_rate"])
def test_forget_refuses_an_unreadable_amount(tmp_path: Path, column: str) -> None:
    place = site(tmp_path / "s")
    instance(place, unseen=True)
    root = place.access.root
    attempt = value(root, ATTEMPT + "'instance'")
    damaged(root, f"UPDATE instance_terms SET {column} = 'x'")  # noqa: S608
    at = desk(place, tmp_path, EMPTY)
    said = refusal(at, forget_command, "--instance", "vast:9")
    assert f"creation attempt {attempt} cannot be read" in said
    assert at.prompts == []


def test_destroy_instance_advises_no_command_without_terms(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    instance(place, unseen=True)
    damaged(place.access.root, "DELETE FROM instance_terms")
    said = refusal(desk(place, tmp_path), DESTROY, "vast:9", "--yes")
    assert "Missing accepted terms for creation attempt" in said
    assert CONSOLE in said
    assert "destroy-instance" not in said
    assert "forget" not in said


def test_destroy_volume_refuses_an_unreadable_price(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    fresh_rental(place, unseen=True)
    root = place.access.root
    attempt = value(root, ATTEMPT + "'volume'")
    damaged(root, "UPDATE volume_terms SET price_per_gb_month = 'x'")
    said = refusal(desk(place, tmp_path), DESTROY_VOLUME, "vast:11", "--yes")
    assert f"creation attempt {attempt} cannot be read" in said
    assert "The volume vast:11 may still exist and be billing" in said
    assert CONSOLE in said
    assert "destroy-volume" not in said
