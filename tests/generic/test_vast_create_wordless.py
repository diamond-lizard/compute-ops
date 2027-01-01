#!/usr/bin/env python3
# Check that a failed Vast instance create keeps no text of its reply in an error.
"""The whole exception chain is walked; only the display-only field holds the reply."""

from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport

from compute_ops.providers.base.provider_failures import FailureCause
from compute_ops.providers.vast.http_types import HttpResponse
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.vast_instances import create_instance

if TYPE_CHECKING:
    from collections.abc import Iterator

SECRET = "SECRET-INSTANCE-KEY"
ECHO = f'"msg": "{SECRET}", "instance_api_key": "{SECRET}"'
CODE = f'"error": "{SECRET}", {ECHO}'
GONE = f'"error": "no_such_ask", {ECHO}, "new_contract": 42'


def chain(error: BaseException | None) -> Iterator[str]:
    """Yield every text an exception, its causes and its contexts hold."""
    if error is None:
        return
    held = [getattr(error, name, None) for name in ("doc", "object")]
    yield f"{error} {error!r} {error.args} {vars(error)} {held}"
    yield from chain(error.__cause__)
    yield from chain(error.__context__)


def failure_of(status: int, body: str | bytes) -> VastApiError:
    """Send one instance create against this reply and return how it failed."""
    data = body.encode() if isinstance(body, str) else body
    transport = ScriptedTransport([HttpResponse(status, data)])
    with pytest.raises(VastApiError) as failure:
        create_instance(scripted_client(transport), 7, {})
    assert len(transport.requests) == 1
    return failure.value


@pytest.mark.parametrize(
    ("status", "body"),
    [
        (400, f'{{{CODE}, "new_contract": 42}}'),
        (404, f"{{{GONE}}}"),
        (410, f"{{{GONE}}}"),
        (429, f'{{{CODE}, "new_contract": 42}}'),
        (500, f'{{{CODE}, "new_contract": 42}}'),
        (400, f"plain text {SECRET}"),
        (200, f'{{"success": false, {CODE}, "new_contract": 42}}'),
        (200, f'{{"success": true, "new_contract": "{SECRET}"}}'),
        (200, f"not JSON {SECRET}"),
        (200, b"\xff" + SECRET.encode()),
        (200, f'{{"key": "{SECRET}", "price": NaN}}'),
        (200, f'["{SECRET}"]'),
        (403, f"{{{CODE}}}"),
        (503, f"{{{CODE}}}"),
    ],
)
def test_no_part_of_the_chain_holds_reply_text(status: int, body: str | bytes) -> None:
    error = failure_of(status, body)
    assert not any(SECRET in text for text in chain(error))
    assert SECRET in (error.provider_failure.shown or "")
    assert SECRET not in repr(error.provider_failure)


@pytest.mark.parametrize(
    ("status", "cause", "gone"),
    [(402, FailureCause.INSUFFICIENT_FUNDS, False), (410, FailureCause.OTHER, True)],
)
def test_status_cause_candidate_and_gone_offer_survive(
    status: int, cause: FailureCause, *, gone: bool
) -> None:
    error = failure_of(status, f"{{{GONE}}}")
    facts = error.provider_failure
    assert (facts.cause, facts.candidate_id, facts.offer_gone) == (cause, "42", gone)
    assert f"answered {status}" in str(error)
