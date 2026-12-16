#!/usr/bin/env python3
# Check the refusals that come before anything is sent, with make pytest.
"""Tests for the refusals that come before anything is sent."""

import io
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from destroy_answers import GONE, deletes
from destroy_ledger import recorded
from destroy_records import instance
from destroy_support import destroy_instance, site
from fake_client import scripted_client
from fake_terminal import unexpected_prompt
from fake_transport import ScriptedTransport
from state_fixtures import ScriptedOwner

from vast_engine.confirmation import Confirmation, ConfirmationRequiredError
from vast_engine.destroy_flow import Plan, destroy_instance_deliberately
from vast_engine.destroy_preview import DestructionPreview, instance_preview
from vast_engine.instance_states import InstanceAbsentError
from vast_engine.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


def preview_of() -> DestructionPreview:
    """Return the preview of destroying one instance that has run three hours."""
    return instance_preview(9, "speakjump_ops_abc", 0.4, 3.0)


def planned(place: Site, confirmation: Confirmation) -> Plan:
    """Return the site's plan, agreed to in the given way."""
    return replace(place.plan(), confirmation=confirmation)


def test_a_non_interactive_caller_is_refused_rather_than_prompted(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    transport = ScriptedTransport([])
    with pytest.raises(ConfirmationRequiredError, match="in advance"):
        destroy_instance_deliberately(
            scripted_client(transport),
            place.access,
            9,
            preview_of(),
            planned(
                place,
                Confirmation(ask=unexpected_prompt, input_stream=io.StringIO()),
            ),
        )
    assert transport.requests == []


def test_an_unverifiable_owner_refuses_before_any_send(tmp_path: Path) -> None:
    place = site(tmp_path)
    instance(place)
    unproven = replace(place.access, verify=ScriptedOwner((None,)))
    transport = ScriptedTransport([])
    with pytest.raises(StateError, match="Verify the provider account"):
        destroy_instance_deliberately(
            scripted_client(transport),
            unproven,
            9,
            preview_of(),
            place.plan(),
        )
    assert transport.requests == []
    assert recorded(place) == (("instance", "9"),)


def test_an_instance_the_account_no_longer_lists_is_never_sent_a_delete(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    instance(place)
    transport = ScriptedTransport([GONE])
    with pytest.raises(InstanceAbsentError, match="nothing to destroy"):
        destroy_instance(place, transport)
    assert deletes(transport.requests) == []
    assert recorded(place) == (("instance", "9"),)
