#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_damaged_price_commands.py
"""status and destroy-volume go on over a damaged price of a bought volume."""

import json
from typing import TYPE_CHECKING

import pytest
from cli_damaged_records_support import damaged
from cli_report_support import Machine
from cli_report_wire import Listings
from cli_resource_action_destroy_support import DESTROY_VOLUME, sent
from cli_resource_action_support import Desk
from common_render_text_support import table_rows
from damaged_price_support import BOTH, HOURLY, MONTHLY, bought, saved_prices
from destroy_answers import DELETED, EMPTY, LISTED
from destroy_support import site
from fake_transport import ScriptedTransport, ok
from resource_fixtures import destroyed

from compute_ops.core.state.deletion_types import Presence, TargetCheck

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

UNKNOWN = "unknown (the saved price is damaged)"
ROW = {"id": 9, "machine_id": 20, "disk_space": 200.0, "instances": []}


class _Listed(Listings):
    """An account holding volume 9 and no instance."""

    def send(self, request: HttpRequest) -> HttpResponse:
        """List the volume; answer every other read as usual."""
        answered = super().send(request)
        if "/volumes/" in request.url:
            return ok(json.dumps({"volumes": [ROW]}))
        return answered


class _Deleting(ScriptedTransport):
    """List volume 11 and no instance, and accept the delete."""

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer by route."""
        listed = EMPTY if "/instances/" in request.url else LISTED
        self.answers.append(DELETED if request.method == "DELETE" else listed)
        return super().send(request)


@pytest.mark.parametrize(
    ("sql", "names", "accepted"),
    [
        (MONTHLY, ["price_per_gb_month"], UNKNOWN),
        (HOURLY, ["quoted_hourly"], "0.09/GB-month USD"),
        (BOTH, ["price_per_gb_month", "quoted_hourly"], UNKNOWN),
    ],
)
def test_status_shows_a_damaged_price_in_text_and_json(
    tmp_path: Path, sql: str, names: list[str], accepted: str
) -> None:
    place = site(tmp_path / "s")
    bought(place.bound)
    root = place.access.root
    damaged(root, sql)
    before = saved_prices(root)
    machine = Machine(tmp_path, root, place.bound.account, _Listed())
    done = machine.run("status", machine.config(), "--json")
    assert done.exit_code == 0, (done.stderr, done.exception)
    resources = json.loads(done.stdout)["resources"]
    (terms,) = (row["terms"] for row in resources if row["kind"] == "volume")
    assert terms["damaged"] == names
    assert [terms[name] for name in names] == [None] * len(names)
    text = machine.run("status", machine.config())
    assert text.exit_code == 0, (text.stderr, text.exception)
    rows = table_rows(text.stdout, "Resources")
    (cells,) = (row for row in rows if row["Kind"] == "volume")
    assert cells["Accepted"] == accepted
    assert saved_prices(root) == before


@pytest.mark.parametrize("sql", [MONTHLY, HOURLY, BOTH])
def test_destroy_volume_deletes_over_a_damaged_price(tmp_path: Path, sql: str) -> None:
    place = site(tmp_path / "s")
    machine = bought(place.bound, "11", "9")
    ref = machine.target.identity
    destroyed(place.bound, TargetCheck(ref, machine.target.kind, Presence.LIVE))
    root = place.access.root
    damaged(root, sql)
    before = saved_prices(root)
    at = Desk(tmp_path, root, _Deleting([]), place.bound.account)
    done = at.invoke(DESTROY_VOLUME, "vast:11", "--yes")
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert "Destroyed volume vast:11." in done.stdout
    assert sent(at) == ["/api/v0/volumes/"]
    assert saved_prices(root) == before
