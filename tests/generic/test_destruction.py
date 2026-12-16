"""Tests for destroying deliberately, and for never destroying by accident."""

import io
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from destroy_answers import DELETED, LIVE, deletes
from destroy_ledger import recorded
from destroy_records import instance
from destroy_support import site
from fake_client import scripted_client
from fake_terminal import FakeTerminal
from fake_transport import ScriptedTransport

from vast_engine.confirmation import Confirmation
from vast_engine.destroy_flow import Plan, destroy_instance_deliberately
from vast_engine.destroy_preview import DestructionPreview, instance_preview
from vast_engine.destruction import DestructionDeclinedError

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


def preview_of() -> DestructionPreview:
    """Return the preview of destroying one instance that has run three hours."""
    return instance_preview(9, "speakjump_ops_abc", 0.4, 3.0)


def planned(place: Site, confirmation: Confirmation) -> Plan:
    """Return the site's plan, agreed to in the given way."""
    return replace(place.plan(), confirmation=confirmation)


def test_advance_consent_still_shows_work_at_risk(tmp_path: Path) -> None:
    place = site(tmp_path)
    instance(place)
    output = io.StringIO()
    shown = instance_preview(9, "worker", 0.4, 3.0, running_work=lambda _: ("batch-7",))
    transport = ScriptedTransport([LIVE, DELETED])
    destroy_instance_deliberately(
        scripted_client(transport),
        place.access,
        9,
        shown,
        planned(place, Confirmation(given_in_advance=True, output=output)),
    )
    assert "batch-7" in output.getvalue()
    assert deletes(transport.requests) == ["/api/v0/instances/9/"]


def test_a_declined_destruction_sends_nothing_and_changes_nothing(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    instance(place)
    transport = ScriptedTransport([])
    with pytest.raises(DestructionDeclinedError):
        destroy_instance_deliberately(
            scripted_client(transport),
            place.access,
            9,
            preview_of(),
            planned(
                place, Confirmation(ask=lambda _: "no", input_stream=FakeTerminal())
            ),
        )
    assert transport.requests == []
    assert recorded(place) == (("instance", "9"),)
