"""Tests for destroying deliberately, and for never destroying by accident."""

import io
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from destroy_answers import DELETED, EMPTY, LIVE, deletes
from destroy_ledger import recorded
from destroy_records import instance
from fake_client import scripted_client
from fake_terminal import FakeTerminal
from fake_transport import ScriptedTransport
from shown_support import shown

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.destruction import DestructionDeclinedError
from compute_ops.providers.vast.destroy_flow import destroy_instance_deliberately

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

    from compute_ops.core.destroy_run import Plan


def planned(place: Site, confirmation: Confirmation) -> Plan:
    """Return the site's plan, agreed to in the given way."""
    return replace(place.plan(), confirmation=confirmation)


def test_advance_consent_still_shows_work_at_risk(installed_site: Site) -> None:
    place = installed_site
    instance(place)
    output = io.StringIO()
    preview = shown(place, work=("batch-7",))
    transport = ScriptedTransport([LIVE, DELETED, EMPTY])
    destroy_instance_deliberately(
        scripted_client(transport),
        place.access,
        9,
        preview,
        planned(place, Confirmation(given_in_advance=True, output=output)),
    )
    assert "batch-7" in output.getvalue()
    assert deletes(transport.requests) == ["/api/v0/instances/9/"]


def test_a_declined_destruction_sends_nothing_and_changes_nothing(
    installed_site: Site,
) -> None:
    place = installed_site
    instance(place)
    transport = ScriptedTransport([])
    with pytest.raises(DestructionDeclinedError):
        destroy_instance_deliberately(
            scripted_client(transport),
            place.access,
            9,
            shown(place),
            planned(
                place, Confirmation(ask=lambda _: "no", input_stream=FakeTerminal())
            ),
        )
    assert transport.requests == []
    assert recorded(place) == (("instance", "9"),)
