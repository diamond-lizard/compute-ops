"""Tests for the status listing: cost, machine, and how to be reached."""

from decimal import Decimal
from typing import TYPE_CHECKING

from attempt_support import COMPUTE
from destroy_support import site
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from report_support import INSTANCE_ANSWER, NOW, access_of, client_for, listed, pins_of
from resource_fixtures import adopted
from retrieval_support import config, pinned

from vast_engine.identity import ResourceKind
from vast_engine.reconcile import reconcile
from vast_engine.reconcile_types import Reconciliation, ResourceView
from vast_engine.status_render import status_markdown
from vast_engine.status_view import status_rows

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.usable_known_hosts import PinLookup

GONE_ANSWER = '{"instances": null}'
VOLUME = ResourceView("volume", "volume-1", vast_id=55, machine_id=1)


def rows_for(
    report: Reconciliation, pins: PinLookup, answer: str = INSTANCE_ANSWER
) -> list[dict[str, object]]:
    """Return the status rows for a report, the provider answering once."""
    client = scripted_client(ScriptedTransport([ok(answer)]))
    return status_rows(client, config(), report, pins, NOW)


def test_a_recorded_instance_shows_its_accepted_price_and_a_strict_command(
    tmp_path: Path,
) -> None:
    held = pinned(tmp_path)
    report = reconcile(client_for([listed(9, machine=6)]), access_of(held.bound))
    row = rows_for(report, held.lookup)[0]
    assert row["machine_id"] == 6
    assert row["price_per_hour"] == float(COMPUTE.hourly_rate)
    estimate = row["cost_estimate"]
    assert isinstance(estimate, str)
    assert "2.0h" in estimate
    assert "$0.02 so far" in estimate
    assert "StrictHostKeyChecking=yes" in str(row["reach"])
    assert "fetch" not in row


def test_an_unpinned_instance_keeps_its_price_but_gets_no_command(
    tmp_path: Path,
) -> None:
    held = pinned(tmp_path, "none")
    report = reconcile(client_for([listed(9, machine=6)]), access_of(held.bound))
    row = rows_for(report, held.lookup)[0]
    assert row["price_per_hour"] == float(COMPUTE.hourly_rate)
    assert row["reach"] is None


def test_a_manual_instance_has_an_unknown_price_never_a_zero(tmp_path: Path) -> None:
    place = site(tmp_path)
    adopted(place.bound, "9", ResourceKind.INSTANCE)
    report = reconcile(client_for([listed(9, machine=6)]), place.access)
    row = rows_for(report, pins_of(place))[0]
    assert report.live[0].rate is None
    assert "price_per_hour" not in row
    assert "cost_estimate" not in row
    assert row["reach"] is None
    assert "| - " in status_markdown(report.live, [row])


def test_an_instance_nobody_records_shows_neither_cost_nor_commands(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    report = reconcile(client_for([listed(9, machine=6)]), place.access)
    row = rows_for(report, pins_of(place))[0]
    assert row["reach"] is None
    assert not {"fetch", "price_per_hour", "cost_estimate"} & row.keys()


def test_an_instance_the_account_dropped_says_so_instead_of_guessing(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    priced = ResourceView("instance", "i-9", 9, 6, Decimal("0.3"))
    report = Reconciliation(live=(priced, VOLUME))
    rows = rows_for(report, pins_of(place), GONE_ANSWER)
    assert rows[0]["note"] == "vast.ai no longer lists this instance"
    assert "price_per_hour" not in rows[0]
    assert "reach" not in rows[0]
    assert rows[1] == {"label": "volume-1", "machine_id": 1}
