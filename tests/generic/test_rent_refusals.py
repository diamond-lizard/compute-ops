"""Tests for the offers and situations renting refuses outright."""

import io
from typing import TYPE_CHECKING

import pytest
from fake_access import reopened
from fake_client import scripted_client
from fake_rental import needing, offer_answer, request
from fake_terminal import FakeTerminal, unexpected_prompt
from fake_transport import ScriptedTransport, ok

from compute_ops.core.confirmation import Confirmation, ConfirmationRequiredError
from compute_ops.providers.vast.offer_validation import OfferUnsuitableError
from compute_ops.providers.vast.rent import RentalDeclinedError, rent_named_offer

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound


def test_an_interruptible_offer_is_refused_before_anything_is_rented(
    installed_bound: Bound,
) -> None:
    access = reopened(installed_bound)
    transport = ScriptedTransport([ok(offer_answer(is_bid=True))])
    with pytest.raises(OfferUnsuitableError) as raised:
        rent_named_offer(
            scripted_client(transport),
            access,
            request(),
            Confirmation(given_in_advance=True),
        )
    assert "interruptible" in str(raised.value)
    assert len(transport.requests) == 1


def test_an_offer_with_too_few_gpus_is_refused(installed_bound: Bound) -> None:
    access = reopened(installed_bound)
    transport = ScriptedTransport([ok(offer_answer())])
    with pytest.raises(OfferUnsuitableError, match="2 are needed"):
        rent_named_offer(
            scripted_client(transport),
            access,
            request(requirement=needing(gpu_count=2)),
            Confirmation(given_in_advance=True),
        )


def test_an_offer_with_too_little_memory_per_gpu_is_refused(
    installed_bound: Bound,
) -> None:
    access = reopened(installed_bound)
    transport = ScriptedTransport([ok(offer_answer())])
    with pytest.raises(OfferUnsuitableError, match="per GPU are needed"):
        rent_named_offer(
            scripted_client(transport),
            access,
            request(requirement=needing(gpu_ram_gb=48.0)),
            Confirmation(given_in_advance=True),
        )


def test_a_declined_confirmation_rents_nothing(installed_bound: Bound) -> None:
    access = reopened(installed_bound)
    transport = ScriptedTransport([ok(offer_answer())])
    with pytest.raises(RentalDeclinedError):
        rent_named_offer(
            scripted_client(transport),
            access,
            request(),
            Confirmation(ask=lambda _: "no", input_stream=FakeTerminal()),
        )
    assert len(transport.requests) == 1


def test_a_non_interactive_caller_is_refused_rather_than_prompted(
    installed_bound: Bound,
) -> None:
    access = reopened(installed_bound)
    transport = ScriptedTransport([ok(offer_answer())])
    with pytest.raises(ConfirmationRequiredError, match="in advance"):
        rent_named_offer(
            scripted_client(transport),
            access,
            request(),
            Confirmation(ask=unexpected_prompt, input_stream=io.StringIO()),
        )
    (lookup,) = transport.requests
    assert lookup.method == "POST"
    assert lookup.url.endswith("/api/v0/bundles/")
