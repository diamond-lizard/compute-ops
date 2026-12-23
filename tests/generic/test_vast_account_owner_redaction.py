#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_vast_account_owner_redaction.py
"""A refused key listing may echo rows; nothing it says is ever repeated."""

import traceback
from typing import TYPE_CHECKING

import pytest
from fake_client import API_KEY, POLICY
from fake_transport import ScriptedTransport
from vast_account_owner_support import SECRET, clock, user

from compute_ops.core.retry_recovery import Recovery
from compute_ops.core.retry_reporting import report_to_stderr
from compute_ops.providers.base.provider_failures import FailureCause
from compute_ops.providers.vast.account_owner import verify_personal_account
from compute_ops.providers.vast.http_types import HttpResponse
from compute_ops.providers.vast.vast_client import VastClient
from compute_ops.providers.vast.vast_errors import ApiStatusError, VastApiError

if TYPE_CHECKING:
    from compute_ops.core.retry_reporting import RetryNotice

ROWS = f'"apikeys": [{{"id": 7, "key": "{SECRET}"}}]'
BODIES = {
    "no-message": f'{{"success": false, "error": "{SECRET}", {ROWS}}}',
    "message": f'{{"error": "{SECRET}", "msg": "{SECRET}", {ROWS}}}',
    "plain": f"denied {SECRET}",
}
STATUSES = [
    (401, FailureCause.AUTH, 1),
    (403, FailureCause.ACCESS_DENIED, 1),
    (429, FailureCause.RATE_LIMIT, POLICY.max_attempts),
    (502, FailureCause.SERVER, POLICY.max_attempts),
]


@pytest.mark.parametrize("body", BODIES.values(), ids=BODIES)
@pytest.mark.parametrize(("status", "cause", "sends"), STATUSES)
def test_a_refused_key_listing_quotes_nothing_it_received(
    capsys: pytest.CaptureFixture[str],
    body: str,
    status: int,
    cause: FailureCause,
    sends: int,
) -> None:
    refusal = HttpResponse(status, body.encode())
    transport = ScriptedTransport([user(), *[refusal] * sends])
    notices: list[RetryNotice] = []

    def report(notice: RetryNotice) -> None:
        notices.append(notice)
        report_to_stderr(notice)

    client = VastClient(transport, API_KEY, Recovery(POLICY, report, lambda _: None))
    with pytest.raises(VastApiError) as caught:
        verify_personal_account(client, clock)
    error = caught.value
    assert error.provider_failure.cause is cause
    assert (error.__cause__, error.__context__) == (None, None)
    shown = "".join(traceback.format_exception(error))
    shown += str(error) + repr(error) + repr(vars(error)) + repr(notices)
    assert SECRET not in shown + capsys.readouterr().err
    assert len(notices) == sends - 1
    if isinstance(error, ApiStatusError):
        assert (error.status, error.error_code, error.detail) == (status, None, "")
