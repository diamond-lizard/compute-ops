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
from retrieval_support import config

from vast_engine.instance_states import InstanceAbsentError
from vast_engine.reconcile_types import Reconciliation
from vast_engine.retrieval import commands_for
from vast_engine.status_view import status_rows
from vast_engine.vast_errors import VastApiError

pytest_plugins = ("carried_pin_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from retrieval_support import Pinned

    from vast_engine.http_types import HttpResponse
    from vast_engine.state.bindings import VerifiedAccount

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
        client, config(), held.lookup, held.identity, "/data/a b", verify=verify
    )
    assert found["endpoint_check"] == expected
    assert_strict(found["reach"], held, "ssh", "-p")
    parts = assert_strict(found["fetch"], held, "scp", "-P")
    assert parts[-2:] == ["root@proxy:/data/a b", "."]
    assert len(transport.requests) == 1
    assert state_of(held) == before


def test_an_ordinary_pin_keeps_its_ordinary_behaviour(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=False)
    client, _, verify = provider(GOOD)
    row = status_rows(client, config(), LIVE, held.lookup, 0, verify=verify)[0]
    assert "endpoint_check" not in row
    assert "StrictHostKeyChecking=yes" in str(row["reach"])
    assert " -F " not in str(row["reach"])
    assert verify is not None
    assert verify.clients == []
    client, _, verify = provider(ok(instance_at("elsewhere", 200)))
    moved = status_rows(client, config(), LIVE, held.lookup, 0, verify=verify)[0]
    assert moved["reach"] is None


def test_an_ordinary_pin_still_raises_a_failed_lookup(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=False)
    client, _, verify = provider(FAILED)
    with pytest.raises(VastApiError):
        status_rows(client, config(), LIVE, held.lookup, 0, verify=verify)
    client, _, verify = provider(FAILED)
    with pytest.raises(VastApiError):
        commands_for(client, config(), held.lookup, held.identity, verify=verify)
    client, _, verify = provider(ABSENT)
    with pytest.raises(InstanceAbsentError):
        commands_for(client, config(), held.lookup, held.identity, verify=verify)
