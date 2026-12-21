#!/usr/bin/env python3
# Check that a report refuses a join it cannot prove instead of guessing.
"""Tests for the comparisons a report refuses rather than guesses."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from report_support import OURS, client_for
from resource_fixtures import adopted
from state_fixtures import ScriptedOwner

from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.reconcile import reconcile

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from collections.abc import Callable

    from destroy_support import Site

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

ANSWERS = [ok('{"instances": [], "next_token": null}'), ok('{"volumes": []}')]


class Meddling(ScriptedTransport):
    """Changes the local state while the provider is being listed."""

    def __init__(self, action: Callable[[], object]) -> None:
        """Answer one empty account, acting once before the first reply."""
        super().__init__(ANSWERS)
        self.action = action

    def send(self, request: HttpRequest) -> HttpResponse:
        """Act on the first request, then answer from the script."""
        if not self.requests:
            self.action()
        return super().send(request)


def test_a_proof_for_another_account_refuses_before_any_request(
    installed_site: Site,
) -> None:
    place = installed_site
    stranger = replace(place.bound.account, account_id="somebody-else")
    transport = ScriptedTransport([])
    access = replace(place.access, verify=ScriptedOwner((stranger,)))
    with pytest.raises(StateError, match="binding mismatch"):
        reconcile(scripted_client(transport), access)
    assert transport.requests == []


def test_an_unverified_owner_refuses_before_any_request(installed_site: Site) -> None:
    place = installed_site
    transport = ScriptedTransport([])
    access = replace(place.access, verify=ScriptedOwner((None,)))
    with pytest.raises(StateError, match="Verify the provider account"):
        reconcile(scripted_client(transport), access)
    assert transport.requests == []


def test_a_labelled_row_without_an_identifier_is_not_guessed_at(
    installed_site: Site,
) -> None:
    place = installed_site
    with pytest.raises(StateError, match="without an identifier"):
        reconcile(client_for([{"label": OURS}]), place.access)


@pytest.mark.parametrize("native", ["9", True, 1.5, -1])
def test_a_labelled_row_with_a_malformed_identifier_is_not_guessed_at(
    installed_site: Site,
    native: object,
) -> None:
    place = installed_site
    row = {"id": native, "label": OURS, "name": OURS}
    with pytest.raises(StateError, match="without an identifier"):
        reconcile(client_for([row]), place.access)
    with pytest.raises(StateError, match="without an identifier"):
        reconcile(client_for([], [row]), place.access)


def test_local_state_that_changes_while_listing_discards_the_report(
    installed_site: Site,
) -> None:
    place = installed_site
    meddling = Meddling(lambda: adopted(place.bound, "77", ResourceKind.VOLUME))
    with pytest.raises(StateError, match="refresh"):
        reconcile(scripted_client(meddling), place.access)
