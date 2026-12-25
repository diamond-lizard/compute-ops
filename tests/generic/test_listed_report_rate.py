#!/usr/bin/env python3
# Check a status report shows Vast's price beside the accepted one, make pytest.
"""A real rental and report; only the wire, ssh and the report time are fakes."""

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from library_api_support import rig_session
from rent_lifecycle_support import rows
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import Wire, answer

from compute_ops.core.rent_types import Status
from compute_ops.reports import (
    RenderOptions,
    ReportMode,
    build_report,
    render_report,
)

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

ACCEPTED = "SELECT hourly_rate FROM instance_terms"


class Volumeless(Wire):
    """A rental wire which also lists no volume, as a report asks."""

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer the volume listing here and every other route as a rental."""
        if urlsplit(request.url).path != "/api/v0/volumes/":
            return super().send(request)
        self.requests.append(request)
        return answer({"volumes": []})


def rendered(rig: Rig, *, as_json: bool) -> str:
    """Render a status report of the account now."""
    now = datetime(2026, 1, 1, tzinfo=UTC)
    options = RenderOptions(mode=ReportMode.STATUS, as_json=as_json, now=now)
    return render_report(build_report(rig_session(rig)), options).text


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
