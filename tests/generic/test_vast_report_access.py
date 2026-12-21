#!/usr/bin/env python3
# Drive the Vast report inventory's proof and refusals through the offline transport.
"""Proof comes from the same client; refusals leave classified and free of wire text."""

from typing import TYPE_CHECKING

import pytest
from fake_client import API_KEY, scripted_client
from fake_transport import ScriptedTransport, refused
from vast_report_support import PROOF

from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.vast.report_inventory import report_inventory
from compute_ops.providers.vast.vast_errors import ApiStatusError

if TYPE_CHECKING:
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.vast_client import VastClient


def test_refusal_is_classified_without_wire_text_or_key() -> None:
    answer = refused(401, "bad_key", f"secret detail {API_KEY}")
    transport = ScriptedTransport([answer])
    source = report_inventory(scripted_client(transport), lambda _: PROOF)
    with pytest.raises(ProviderCallError) as caught:
        source.list_instances()
    assert caught.value.failure == ProviderFailure(FailureCause.AUTH)
    assert "secret" not in str(caught.value)
    assert API_KEY not in str(caught.value)
    assert caught.value.__cause__ is None
    assert len(transport.requests) == 1


def test_access_is_proven_through_the_same_client_without_any_call() -> None:
    transport = ScriptedTransport([])
    client = scripted_client(transport)
    seen: list[VastClient] = []

    def verify(given: VastClient) -> VerifiedAccount:
        seen.append(given)
        return PROOF

    source = report_inventory(client, verify)
    assert source.name == "vast"
    assert source.check_access() is PROOF
    assert seen == [client]
    assert transport.requests == []


def test_unproven_or_failed_verification_is_a_classified_failure() -> None:
    client = scripted_client(ScriptedTransport([]))
    unproven = report_inventory(client, lambda _: None).check_access()
    assert unproven == ProviderFailure(FailureCause.OWNER_PROOF_UNAVAILABLE)

    def refuse(_: VastClient) -> VerifiedAccount:
        description = "verify"
        raise ApiStatusError(description, 403, None, "denied")

    denied = report_inventory(client, refuse).check_access()
    assert denied == ProviderFailure(FailureCause.ACCESS_DENIED)
