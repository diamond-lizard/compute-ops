#!/usr/bin/env python3
# Check an offer that is gone fails clearly and is never substituted, with make pytest.
"""A refused create is rechecked once and leaves the attempt unclear."""

from typing import TYPE_CHECKING

import pytest
from fake_access import reopened
from fake_client import scripted_client
from fake_rental import offer_answer, request
from fake_transport import ScriptedTransport, ok, refused
from state_fixtures import viewed

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.state.attempts import AttemptStatus, read_attempt
from compute_ops.providers.vast.offer_validation import OfferGoneError
from compute_ops.providers.vast.rent import rent_named_offer

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

NONE_LISTED = '{"instances": [], "next_token": null}'


def test_an_offer_that_has_gone_fails_clearly_and_is_never_substituted(
    installed_bound: Bound,
) -> None:
    access = reopened(installed_bound)
    transport = ScriptedTransport([ok('{"offers": []}')])
    with pytest.raises(OfferGoneError, match="name another offer"):
        rent_named_offer(
            scripted_client(transport),
            access,
            request(),
            Confirmation(given_in_advance=True),
        )
    assert len(transport.requests) == 1


def test_an_offer_taken_between_naming_and_accepting_fails_clearly(
    installed_bound: Bound,
) -> None:
    bound = installed_bound
    access = reopened(bound)
    gone = refused(410, "no_such_ask", "no longer available")
    answers = [ok(offer_answer()), ok(offer_answer()), gone, ok(NONE_LISTED)]
    transport = ScriptedTransport(answers)
    with pytest.raises(OfferGoneError):
        rent_named_offer(
            scripted_client(transport),
            access,
            request(),
            Confirmation(given_in_advance=True),
        )
    methods = [item.method for item in transport.requests]
    assert methods == ["POST", "POST", "PUT", "GET"]
    with viewed(bound.root) as db:
        (row,) = db.execute("SELECT attempt_id FROM attempt").fetchall()
        assert read_attempt(db, row[0]).status is AttemptStatus.UNCLEAR
