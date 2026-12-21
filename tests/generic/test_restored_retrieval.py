#!/usr/bin/env python3
# Check copy-back for restored pins and that ordinary pins behave as before.
"""Retrieval shows saved scp and ssh commands; ordinary semantics are unchanged."""

from typing import TYPE_CHECKING

import pytest
from checked_provider import instance_at
from checked_support import kept_pin
from fake_transport import ok
from restored_support import (
    ABSENT,
    CASES,
    FAILED,
    GOOD,
    VIEW,
    assert_strict,
    provider,
    state_of,
)
from retrieval_support import KEY_PATH

from compute_ops.core.reconcile_types import Reconciliation
from compute_ops.providers.vast.instance_states import InstanceAbsentError
from compute_ops.providers.vast.report_instance_source import report_run
from compute_ops.providers.vast.restored_status import InstanceUnobservedError
from compute_ops.providers.vast.retrieval import commands_for
from compute_ops.providers.vast.status_view import status_rows

pytest_plugins = ("carried_pin_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from retrieval_support import Pinned

    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.http_types import HttpResponse

LIVE = Reconciliation(live=(VIEW,))


@pytest.mark.parametrize(("expected", "answer", "proof", "supplied"), CASES)
def test_copy_back_is_shown_with_the_same_check(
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
    found = commands_for(
        report_run(client, verify), KEY_PATH, held.lookup, held.identity, "/data/a b"
    )
    assert found["endpoint_check"] == expected
    assert_strict(found["reach"], held, "ssh")
    parts = assert_strict(found["fetch"], held, "scp")
    assert parts[-4:] == ["-s", "--", "root@proxy:/data/a b", "."]
    assert len(transport.requests) == 1
    assert state_of(held) == before


def test_an_ordinary_pin_keeps_its_ordinary_behaviour(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=False)
    client, _, verify = provider(GOOD)
    row = status_rows(report_run(client, verify), KEY_PATH, LIVE, held.lookup, 0)[0]
    assert "endpoint_check" not in row
    assert_strict(row["reach"], held, "ssh")
    assert verify is not None
    assert verify.clients == []
    client, _, verify = provider(ok(instance_at("elsewhere", 200)))
    run = report_run(client, verify)
    moved = status_rows(run, KEY_PATH, LIVE, held.lookup, 0)[0]
    assert moved["reach"] is None


def test_an_ordinary_pin_still_raises_a_failed_lookup(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=False)
    client, _, verify = provider(FAILED)
    with pytest.raises(InstanceUnobservedError):
        status_rows(report_run(client, verify), KEY_PATH, LIVE, held.lookup, 0)
    client, _, verify = provider(FAILED)
    with pytest.raises(InstanceUnobservedError):
        commands_for(report_run(client, verify), KEY_PATH, held.lookup, held.identity)
    client, _, verify = provider(ABSENT)
    with pytest.raises(InstanceAbsentError):
        commands_for(report_run(client, verify), KEY_PATH, held.lookup, held.identity)
