"""Tests for the status listing: cost, machine, and how to be reached."""

from pathlib import Path

from fake_client import scripted_client
from fake_preview import INSTANCE_ANSWER, NOW, areas, config, record_instance
from fake_transport import ScriptedTransport

from vast_engine.http_types import HttpResponse
from vast_engine.reconcile_types import Reconciliation, ResourceView
from vast_engine.status_view import status_rows

GONE_ANSWER = '{"instances": null}'


def report_with_instance_and_volume() -> Reconciliation:
    """Return a comparison finding one live instance and one live volume."""
    return Reconciliation(
        live=(
            ResourceView("instance", "instance-9", vast_id=9, machine_id=6),
            ResourceView("volume", "volume-1", vast_id=55, machine_id=1),
        ),
    )


def test_rows_carry_machine_cost_and_commands(tmp_path: Path) -> None:
    record_instance(areas(tmp_path)[0], 9)
    rows = status_rows(
        scripted_client(ScriptedTransport([HttpResponse(200, INSTANCE_ANSWER)])),
        config(),
        report_with_instance_and_volume(),
        areas(tmp_path),
        NOW,
    )
    assert rows[1] == {"label": "volume-1", "machine_id": 1}
    row = rows[0]
    assert row["machine_id"] == 6
    assert row["price_per_hour"] == 0.3
    estimate = row["cost_estimate"]
    assert isinstance(estimate, str)
    assert "2.0h" in estimate
    assert "$0.60 so far" in estimate
    assert "fetch" not in row
    reach = row["reach"]
    assert isinstance(reach, str)
    assert "/keys/to the machine" in reach


def test_an_instance_nobody_claims_shows_neither_cost_nor_commands(
    tmp_path: Path,
) -> None:
    report = Reconciliation(
        live=(ResourceView("instance", "unclaimed-9", vast_id=9, machine_id=6),),
    )
    rows = status_rows(
        scripted_client(ScriptedTransport([HttpResponse(200, INSTANCE_ANSWER)])),
        config(),
        report,
        areas(tmp_path),
        NOW,
    )
    row = rows[0]
    assert row["reach"] is None
    assert "fetch" not in row
    assert "price_per_hour" not in row
    assert "cost_estimate" not in row


def test_an_instance_the_account_dropped_says_so_instead_of_guessing(
    tmp_path: Path,
) -> None:
    rows = status_rows(
        scripted_client(ScriptedTransport([HttpResponse(200, GONE_ANSWER)])),
        config(),
        report_with_instance_and_volume(),
        areas(tmp_path),
        NOW,
    )
    assert rows[0]["note"] == "vast.ai no longer lists this instance"
    assert "price_per_hour" not in rows[0]
    assert "reach" not in rows[0]
    assert rows[1] == {"label": "volume-1", "machine_id": 1}
