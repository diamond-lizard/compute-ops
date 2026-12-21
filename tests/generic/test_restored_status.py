#!/usr/bin/env python3
# Check status_rows reports a restored pin's endpoint check beside saved commands.
"""Confirmed, changed and unverified all keep the saved address, key and strictness."""

from typing import TYPE_CHECKING

import pytest
from checked_provider import instance_at
from fake_transport import ok
from restored_support import (
    ABSENT,
    CASES,
    FAILED,
    VIEW,
    assert_strict,
    provider,
    state_of,
)
from retrieval_support import KEY_PATH

from compute_ops.core.reconcile_types import Reconciliation
from compute_ops.providers.vast.report_instance_source import report_run
from compute_ops.providers.vast.status_render import status_markdown
from compute_ops.providers.vast.status_view import status_rows

pytest_plugins = ("carried_pin_fixtures",)

if TYPE_CHECKING:
    from retrieval_support import Pinned

    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.http_types import HttpResponse

LIVE = Reconciliation(live=(VIEW,))


@pytest.mark.parametrize(("expected", "answer", "proof", "supplied"), CASES)
def test_status_shows_saved_commands_and_the_endpoint_check(
    cloned_pin: Pinned,
    expected: str,
    answer: HttpResponse,
    proof: VerifiedAccount | None,
    *,
    supplied: bool,
) -> None:
    held = cloned_pin
    before = state_of(held)
    client, transport, verify = provider(answer, proof=proof, supplied=supplied)
    row = status_rows(report_run(client, verify), KEY_PATH, LIVE, held.lookup, 0)[0]
    assert row["endpoint_check"] == expected
    assert_strict(row["reach"], held, "ssh")
    note = str(row["endpoint_note"])
    assert "not a live SSH check" in note
    assert ("WARNING" in note) is (expected != "confirmed")
    assert [r.url.rpartition("/api/")[2] for r in transport.requests] == [
        "v0/instances/9/"
    ]
    assert state_of(held) == before


def test_a_changed_endpoint_never_replaces_the_saved_address(
    cloned_pin: Pinned,
) -> None:
    held = cloned_pin
    client, _, verify = provider(ok(instance_at("elsewhere", 200)))
    row = status_rows(report_run(client, verify), KEY_PATH, LIVE, held.lookup, 0)[0]
    assert "elsewhere" not in str(row["reach"])
    assert "elsewhere:200" in str(row["endpoint_note"])
    assert "proxy:100" in str(row["endpoint_note"])


def test_a_missing_or_failed_lookup_keeps_the_saved_commands(
    cloned_pin: Pinned,
) -> None:
    held = cloned_pin
    gone, _, verify = provider(ABSENT)
    row = status_rows(report_run(gone, verify), KEY_PATH, LIVE, held.lookup, 0)[0]
    assert row["note"] == "vast.ai no longer lists this instance"
    assert_strict(row["reach"], held, "ssh")
    down, _, verify = provider(FAILED)
    row = status_rows(report_run(down, verify), KEY_PATH, LIVE, held.lookup, 0)[0]
    assert row["note"] == "vast.ai could not be asked about this instance"
    assert "price_per_hour" not in row
    assert_strict(row["reach"], held, "ssh")


def test_the_rendered_listing_puts_the_warning_before_the_command(
    cloned_pin: Pinned,
) -> None:
    held = cloned_pin
    client, _, verify = provider(ok(instance_at("elsewhere", 200)))
    rows = status_rows(report_run(client, verify), KEY_PATH, LIVE, held.lookup, 0)
    text = status_markdown(LIVE.live, rows)
    assert text.index("WARNING endpoint changed") < text.index("ssh -F /dev/null")
