"""Tests for the one mechanism every vast.ai call recovers through."""

from typing import TYPE_CHECKING

import pytest
from fake_client import recording_recovery
from fake_transport import (
    Answer,
    ScriptedTransport,
    lost_connection,
    ok,
    rate_limited,
    server_error,
)

from compute_ops.providers.base.call_kinds import CallKind
from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse
from compute_ops.providers.vast.retry import send_with_retries
from compute_ops.providers.vast.retry_errors import (
    AmbiguousOutcomeError,
    TransientFailurePersistedError,
)

if TYPE_CHECKING:
    from compute_ops.core.retry_recovery import Recovery

REQUEST = HttpRequest("POST", "https://console.vast.ai/api/v0/bundles/")


def send(
    transport: ScriptedTransport,
    kind: CallKind,
    plan: Recovery,
) -> HttpResponse:
    return send_with_retries(transport, REQUEST, kind, "search offers", plan)


def test_a_read_is_retried_after_every_kind_of_transient_failure() -> None:
    recorded = recording_recovery()
    answers: list[Answer] = [rate_limited(), server_error(), lost_connection(), ok()]
    transport = ScriptedTransport(answers)
    assert send(transport, CallKind.READ, recorded.recovery).status == 200
    assert [notice.reason for notice in recorded.notices] == [
        "rate limit",
        "server error",
        "network failure",
    ]


@pytest.mark.parametrize(
    "failure",
    [rate_limited(), server_error(), lost_connection()],
)
def test_a_destruction_is_never_resent_without_a_fresh_charge(
    failure: Answer,
) -> None:
    recorded = recording_recovery()
    transport = ScriptedTransport([failure, ok()])
    with pytest.raises(AmbiguousOutcomeError) as raised:
        send(transport, CallKind.DESTROY, recorded.recovery)
    assert "look the target up" in str(raised.value)
    assert transport.requests == [REQUEST]
    assert recorded.notices == []
    assert recorded.waits == []


@pytest.mark.parametrize(
    "failure",
    [rate_limited(), server_error(), lost_connection()],
)
def test_no_failure_is_retried_for_a_creation_not_even_a_rate_limit(
    failure: Answer,
) -> None:
    recorded = recording_recovery()
    transport = ScriptedTransport([failure, ok()])
    with pytest.raises(AmbiguousOutcomeError) as raised:
        send(transport, CallKind.CREATE, recorded.recovery)
    assert "cannot tell whether this succeeded" in str(raised.value)
    assert transport.requests == [REQUEST]
    assert recorded.notices == []
    assert recorded.waits == []


def test_a_refusal_is_an_answer_rather_than_something_to_retry() -> None:
    recorded = recording_recovery()
    transport = ScriptedTransport([ok('{"error": "invalid_args"}')])
    assert send(transport, CallKind.READ, recorded.recovery).status == 200
    assert recorded.notices == []


def test_repeated_failure_eventually_gives_up_and_says_so() -> None:
    recorded = recording_recovery(max_attempts=3)
    transport = ScriptedTransport([rate_limited(), rate_limited(), rate_limited()])
    with pytest.raises(TransientFailurePersistedError) as raised:
        send(transport, CallKind.READ, recorded.recovery)
    assert "after 3 attempts" in str(raised.value)
    assert recorded.waits == [2.0, 4.0]
