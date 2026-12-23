#!/usr/bin/env python3
# Check unreadable bandwidth charges in destruction previews with make pytest.
"""Charges that cannot be read are said to be unavailable and stop nothing."""

from typing import TYPE_CHECKING

import pytest
from destroy_records import instance
from fake_transport import ScriptedTransport, ok
from preview_charge_support import (
    MARKER,
    ROW,
    STARTED,
    answered,
    shown_detail,
    unavailable,
)

from compute_ops.providers.vast.http_types import NetworkFailureError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from destroy_support import Site
    from fake_transport import Answer

FIRST_PAGE = ok(f'{{"results": [{ROW}], "total": 2, "next_token": "more"}}')


def _lost() -> NetworkFailureError:
    return NetworkFailureError("GET", "https://console.vast.ai/", MARKER)


# The scripted client gives a retryable read three attempts and never waits.
@pytest.mark.parametrize(
    ("replies", "cause"),
    [
        ([answered(400)], "request refused"),
        ([answered(401)], "authentication"),
        ([answered(403)], "access denied"),
        ([answered(429)] * 3, "rate limit"),
        ([answered(503)] * 3, "server"),
        ([_lost()] * 3, "network"),
        ([ok(MARKER)], "unreadable response"),
        ([FIRST_PAGE, answered(403)], "access denied"),
    ],
    ids=[
        "bad-request",
        "unauthorised",
        "denied",
        "rate-limited",
        "server",
        "network",
        "not-json",
        "second-page",
    ],
)
def test_unreadable_charges_are_said_to_be_unavailable(
    replies: Sequence[Answer], cause: str, installed_site: Site
) -> None:
    instance(installed_site)
    transport = ScriptedTransport([STARTED, *replies])
    detail = shown_detail(installed_site, transport)
    assert unavailable(cause) in detail
    assert "has billed" not in detail
    assert "$0.00" not in detail
    assert "$0.51" not in detail
    assert MARKER not in detail
    assert transport.answers == []


@pytest.mark.parametrize(
    "start",
    ["", ', "start_date": null', f', "start_date": "{MARKER}"'],
    ids=["missing", "null", "malformed"],
)
def test_no_usable_start_time_is_said_and_no_ledger_is_read(
    start: str, installed_site: Site
) -> None:
    instance(installed_site)
    transport = ScriptedTransport([ok(f'{{"instances": {{"id": 9{start}}}}}')])
    detail = shown_detail(installed_site, transport)
    assert (
        "; billed bandwidth is unavailable (vast.ai reports no usable start time); "
        in detail
    )
    assert MARKER not in detail
    assert len(transport.requests) == 1
