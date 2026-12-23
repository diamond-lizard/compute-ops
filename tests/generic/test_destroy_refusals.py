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
from destroy_support import destroy_instance
from fake_client import scripted_client
from fake_terminal import unexpected_prompt
from fake_transport import ScriptedTransport
from shown_support import shown
from state_fixtures import ScriptedOwner

from compute_ops.core.confirmation import Confirmation, ConfirmationRequiredError
from compute_ops.core.state.schema import StateError
from compute_ops.providers.vast.destroy_flow import destroy_instance_deliberately
from compute_ops.providers.vast.instance_states import InstanceAbsentError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

    from compute_ops.core.destroy_run import Plan


def planned(place: Site, confirmation: Confirmation) -> Plan:
    """Return the site's plan, agreed to in the given way."""
    return replace(place.plan(), confirmation=confirmation)


def test_a_non_interactive_caller_is_refused_rather_than_prompted(
    installed_site: Site,
) -> None:
    place = installed_site
    transport = ScriptedTransport([])
    with pytest.raises(ConfirmationRequiredError, match="in advance"):
        destroy_instance_deliberately(
            scripted_client(transport),
            place.access,
            9,
            shown(place),
            planned(
                place,
                Confirmation(ask=unexpected_prompt, input_stream=io.StringIO()),
            ),
        )
    assert transport.requests == []


def test_an_unverifiable_owner_refuses_before_any_send(installed_site: Site) -> None:
    place = installed_site
    instance(place)
    unproven = replace(place.access, verify=ScriptedOwner((None,)))
    transport = ScriptedTransport([])
    with pytest.raises(StateError, match="could not be shown to belong"):
        destroy_instance_deliberately(
            scripted_client(transport),
            unproven,
            9,
            shown(place),
            place.plan(),
        )
    assert transport.requests == []
    assert recorded(place) == (("instance", "9"),)


def test_an_instance_the_account_no_longer_lists_is_never_sent_a_delete(
    installed_site: Site,
) -> None:
    place = installed_site
    instance(place)
    transport = ScriptedTransport([GONE])
    with pytest.raises(
        InstanceAbsentError, match=r"nothing to destroy.*forget --instance vast:9"
    ):
        destroy_instance(place, transport)
    assert deletes(transport.requests) == []
    assert recorded(place) == (("instance", "9"),)
