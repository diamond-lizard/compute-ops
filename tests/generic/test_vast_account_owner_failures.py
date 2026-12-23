#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_vast_account_owner_failures.py
"""A read that failed is an error, never a verdict, and quotes no row."""

import traceback

import pytest
from fake_client import POLICY, scripted_client
from fake_transport import (
    Answer,
    ScriptedTransport,
    lost_connection,
    ok,
    rate_limited,
    refused,
    server_error,
)
from vast_account_owner_support import SECRET, clock, user

from compute_ops.providers.base.provider_failures import FailureCause
from compute_ops.providers.vast.account_owner import verify_personal_account
from compute_ops.providers.vast.vast_errors import (
    MalformedResponseError,
    VastApiError,
)

ATTEMPTS = POLICY.max_attempts
FAILURES = [
    ([refused(401, "auth", "bad key")], FailureCause.AUTH),
    ([refused(403, "forbidden", "read denied")], FailureCause.ACCESS_DENIED),
    ([rate_limited()] * ATTEMPTS, FailureCause.RATE_LIMIT),
    ([server_error()] * ATTEMPTS, FailureCause.SERVER),
    ([lost_connection()] * ATTEMPTS, FailureCause.NETWORK),
]


@pytest.mark.parametrize(("answers", "cause"), FAILURES)
def test_a_failed_first_read_raises_and_sends_no_second_request(
    answers: list[Answer], cause: FailureCause
) -> None:
    transport = ScriptedTransport(answers)
    with pytest.raises(VastApiError) as caught:
        verify_personal_account(scripted_client(transport), clock)
    assert caught.value.provider_failure.cause is cause
    assert len(transport.requests) == len(answers)
    assert all(sent.url.endswith("/users/current/") for sent in transport.requests)


@pytest.mark.parametrize(("answers", "cause"), FAILURES)
def test_a_failed_key_listing_raises(
    answers: list[Answer], cause: FailureCause
) -> None:
    transport = ScriptedTransport([user(), *answers])
    with pytest.raises(VastApiError) as caught:
        verify_personal_account(scripted_client(transport), clock)
    assert caught.value.provider_failure.cause is cause


@pytest.mark.parametrize("body", ["not json", "[]", "{}", '{"id": 0}', '{"id": "4"}'])
def test_an_unreadable_user_reply_stops_after_one_request(body: str) -> None:
    transport = ScriptedTransport([ok(body)])
    with pytest.raises(MalformedResponseError):
        verify_personal_account(scripted_client(transport), clock)
    assert len(transport.requests) == 1


@pytest.mark.parametrize(
    "body",
    [
        f"not json {SECRET}",
        f'[{{"key": "{SECRET}"}}]',
        f'{{"keys": [{{"key": "{SECRET}"}}]}}',
        f'{{"apikeys": {{"key": "{SECRET}"}}}}',
        f'{{"apikeys": "{SECRET}"}}',
    ],
)
def test_an_unreadable_key_listing_raises_without_quoting_it(body: str) -> None:
    transport = ScriptedTransport([user(), ok(body)])
    with pytest.raises(MalformedResponseError) as caught:
        verify_personal_account(scripted_client(transport), clock)
    shown = "".join(traceback.format_exception(caught.value))
    assert SECRET not in shown + repr(caught.value)
