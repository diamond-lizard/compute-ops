"""Tests for the one mechanism every vast.ai call recovers through."""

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

from vast_engine.call_kinds import CallKind
from vast_engine.http_types import HttpRequest, HttpResponse
from vast_engine.recovery import Recovery
from vast_engine.retry import send_with_retries
from vast_engine.retry_errors import (
    AmbiguousOutcomeError,
    TransientFailurePersistedError,
)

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


def test_a_destruction_is_retried_after_every_kind_of_transient_failure() -> None:
    recorded = recording_recovery()
    transport = ScriptedTransport([lost_connection(), server_error(), ok()])
    assert send(transport, CallKind.DESTROY, recorded.recovery).status == 200


def test_a_creation_is_retried_only_after_a_rate_limit() -> None:
    recorded = recording_recovery()
    transport = ScriptedTransport([rate_limited(), ok()])
    assert send(transport, CallKind.CREATE, recorded.recovery).status == 200
    assert len(recorded.notices) == 1


@pytest.mark.parametrize("failure", [server_error(), lost_connection()])
def test_any_other_failure_leaves_a_creation_genuinely_unclear(failure: Answer) -> None:
    recorded = recording_recovery()
    transport = ScriptedTransport([failure])
    with pytest.raises(AmbiguousOutcomeError) as raised:
        send(transport, CallKind.CREATE, recorded.recovery)
    assert "cannot tell whether this succeeded" in str(raised.value)
    assert transport.requests == [REQUEST]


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
