"""Tests for the client every vast.ai call goes through."""

import io
import multiprocessing
import sys

import pytest
from fake_client import API_KEY, scripted_client
from fake_transport import ScriptedTransport, ok, rate_limited, refused

from compute_ops.core.retry_reporting import RetryNotice, report_to_stderr
from compute_ops.providers.base.call_kinds import CallKind
from compute_ops.providers.vast.api_call import ApiCall
from compute_ops.providers.vast.vast_errors import (
    ApiStatusError,
    MissingCredentialError,
)

CALL = ApiCall(CallKind.READ, "GET", "/api/v0/instances/7/", "look up instance 7")
INSTANCE = '{"instances": {"id": 7}}'


def test_a_call_carries_the_key_in_a_header_and_never_in_its_url() -> None:
    transport = ScriptedTransport([ok(INSTANCE)])
    scripted_client(transport).perform(CALL)
    request = transport.requests[0]
    assert request.headers["Authorization"] == f"Bearer {API_KEY}"
    assert API_KEY not in request.url
    assert request.url == "https://console.vast.ai/api/v0/instances/7/"


def test_a_client_without_a_key_is_refused_at_once() -> None:
    with pytest.raises(MissingCredentialError):
        scripted_client(ScriptedTransport([]), key="   ")


def _exercise_client() -> None:
    """Forbid command launches only in this disposable interpreter."""
    attempts: list[str] = []

    def reject_command(event: str, _args: tuple[object, ...]) -> None:
        if event in {"subprocess.Popen", "os.system", "os.exec", "os.posix_spawn"}:
            attempts.append(event)
            message = "Unexpected command launch"
            raise AssertionError(message)

    sys.addaudithook(reject_command)
    with pytest.raises(AssertionError, match="Unexpected command launch"):
        sys.audit("subprocess.Popen", "unused", (), None, None)
    assert attempts == ["subprocess.Popen"]
    attempts.clear()
    transport = ScriptedTransport([ok(INSTANCE)])
    assert scripted_client(transport).perform(CALL) == {"instances": {"id": 7}}
    assert not attempts


def test_building_a_client_never_reaches_for_the_password_store() -> None:
    # Audit hooks cannot be removed. Never install one in the test runner.
    with multiprocessing.get_context("spawn").Pool(1) as workers:
        workers.apply_async(_exercise_client).get(timeout=15)


def test_a_refusal_arrives_as_its_status_and_vast_ai_s_own_error_code() -> None:
    transport = ScriptedTransport([refused(404, "no_such_ask", "no longer available")])
    with pytest.raises(ApiStatusError) as raised:
        scripted_client(transport).perform(CALL)
    assert raised.value.status == 404
    assert raised.value.error_code == "no_such_ask"
    assert "no longer available" in str(raised.value)


def test_a_key_echoed_back_by_vast_ai_never_reaches_a_message() -> None:
    transport = ScriptedTransport([refused(401, "auth_error", f"bad key {API_KEY}")])
    with pytest.raises(ApiStatusError) as raised:
        scripted_client(transport).perform(CALL)
    assert API_KEY not in str(raised.value)
    assert "[redacted]" in str(raised.value)


def test_a_retry_notice_never_carries_the_key() -> None:
    stream = io.StringIO()
    notice = RetryNotice("look up instance 7", 1, 3, 1.0, "rate limit", "slow down")
    report_to_stderr(notice, stream)
    assert API_KEY not in stream.getvalue()
    assert "look up instance 7" in stream.getvalue()


def test_recovery_covers_calls_made_through_the_client() -> None:
    transport = ScriptedTransport([rate_limited(), ok(INSTANCE)])
    assert scripted_client(transport).perform(CALL) == {"instances": {"id": 7}}
    assert len(transport.requests) == 2
