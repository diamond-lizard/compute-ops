#!/usr/bin/env python3
# Exercise fresh key registration reads through both inventory backends.
"""Unavailable registration must not be reported as a missing or present key."""

import pytest
from account_cases import (
    PUBLIC,
    TOKENS,
    Registration,
    fake_accounts,
    registration_responses,
)
from fake_client import scripted_client

from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.vast.account_evidence import has_registered_key
from compute_ops.providers.vast.vast_errors import VastApiError


def _registration(
    mode: Registration, *, vast: bool, credential: str
) -> bool | ProviderFailure | VastApiError:
    key = PUBLIC + " workstation"
    if not vast:
        return fake_accounts(mode).registered(credential, key)
    transport = registration_responses(mode, credential)
    observed: bool | VastApiError
    try:
        observed = has_registered_key(scripted_client(transport, credential), key)
    except VastApiError as error:
        observed = error
    assert [
        (request.method, request.url.rsplit("/api/", 1)[1])
        for request in transport.requests
    ] == [("GET", "v0/users/current/"), ("GET", "v0/ssh/")]
    assert all(request.body is None for request in transport.requests)
    return observed


@pytest.mark.parametrize("vast", [False, True], ids=["fake", "vast"])
@pytest.mark.parametrize(
    ("registration", "expected"),
    [
        (Registration.PRESENT, True),
        (Registration.MISSING, False),
        (Registration.DENIED, ProviderFailure(FailureCause.ACCESS_DENIED)),
        (Registration.WRONG_USER, ProviderFailure(FailureCause.UNREADABLE_RESPONSE)),
        (Registration.MALFORMED, ProviderFailure(FailureCause.UNREADABLE_RESPONSE)),
    ],
)
def test_key_lookup_keeps_missing_and_unavailable_distinct(
    registration: Registration,
    *,
    expected: bool | ProviderFailure,
    vast: bool,
) -> None:
    found = _registration(registration, vast=vast, credential=TOKENS[0])
    if isinstance(found, VastApiError):
        assert TOKENS[0] not in str(found)
        found = found.provider_failure
    assert found == expected


@pytest.mark.parametrize("vast", [False, True], ids=["fake", "vast"])
def test_rotated_credential_must_observe_key_removal_freshly(*, vast: bool) -> None:
    assert _registration(Registration.PRESENT, vast=vast, credential=TOKENS[0]) is True
    assert _registration(Registration.MISSING, vast=vast, credential=TOKENS[1]) is False
