#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_setup_registration.py
"""A live-shaped key row passes; an unreadable list says why, not 'missing'."""

import json
from typing import TYPE_CHECKING

import pytest
from cli_setup_registration_support import LIVE_ROW, KeyListing, written
from cli_setup_support import PUBLIC, run
from fake_transport import (
    lost_connection,
    ok,
    rate_limited,
    refused,
    server_error,
)

if TYPE_CHECKING:
    from pathlib import Path

    from fake_transport import Answer

RETRY = "the request failed; retry compute-ops setup-check"
BAD_ROW = [{"user_id": 4, "public_key": "ssh-ed25519 !!reply-marker"}]


ACCESS = "check the API key and its permissions, then rerun compute-ops setup-check"
UNUSABLE = (
    "the provider's reply could not be used to check the key; "
    "rerun compute-ops setup-check, "
    "and if this repeats, confirm the key in the provider's console"
)
OTHER = (
    "the cause was other; rerun compute-ops setup-check "
    "and confirm that the key is listed in the provider's console"
)
CASES = [
    (refused(401, "auth", "reply-marker"), ACCESS),
    (refused(403, "forbidden", "reply-marker"), ACCESS),
    (rate_limited(), RETRY),
    (server_error(), RETRY),
    (lost_connection(), RETRY),
    (ok(json.dumps(BAD_ROW)), UNUSABLE),
    (refused(404, "missing", "reply-marker"), OTHER),
]


def test_the_complete_row_the_live_listing_returns_passes(tmp_path: Path) -> None:
    done = run(written(tmp_path), KeyListing(ok(json.dumps([LIVE_ROW]))))
    assert (done.exit_code, done.stderr) == (0, "")
    assert (
        "ok: vast SSH key registration: "
        "the configured key is registered on the authenticated account"
    ) in done.stdout.splitlines()


def test_a_deleted_row_is_reported_as_not_registered(tmp_path: Path) -> None:
    row = {**LIVE_ROW, "deleted_at": 1.5}
    done = run(written(tmp_path), KeyListing(ok(json.dumps([row]))))
    assert done.exit_code == 1
    assert "failed: vast SSH key registration: key not registered" in done.stdout


@pytest.mark.parametrize(
    ("answer", "advice"),
    CASES,
    ids=["auth", "denied", "rate", "server", "network", "unreadable", "other"],
)
def test_the_reason_and_next_step_are_reported_without_reply_text(
    tmp_path: Path, answer: Answer, advice: str
) -> None:
    account = KeyListing(answer)
    done = run(written(tmp_path), account)
    assert done.exit_code == 1
    # One attempt is the whole retry budget of these settings, so nothing waits.
    assert sum(sent.url.endswith("/ssh/") for sent in account.requests) == 1
    assert (
        "failed: vast SSH key registration: registration could not be verified, "
        f"which does not mean the key is missing: {advice}"
    ) in done.stdout.splitlines()
    for secret in (
        PUBLIC.split()[1],
        "reply-marker",
        "too frequent",
        "bad gateway",
        "reset by peer",
    ):
        assert secret not in done.output
