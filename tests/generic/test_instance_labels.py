#!/usr/bin/env python3
# Check an instance is labelled and recorded before it is sent, with make pytest.
"""The attempt and its exact accepted terms exist before any request leaves."""

import json
from typing import TYPE_CHECKING

from attempt_support import INSTANCE
from creation_support import Probed, started, status_of
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from state_fixtures import viewed

from vast_engine.instance_creation import create_labelled_instance
from vast_engine.labels import is_ours, parse_label
from vast_engine.state.attempts import AttemptStatus, read_attempt

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from state_fixtures import Bound

    from vast_engine.state.terms import Quote

CREATED = '{"success": true, "new_contract": 4242}'
SHAPE = {"image": "pytorch/pytorch:2.4.1", "disk": 64}


def sent_label(transport: ScriptedTransport, index: int) -> str:
    """Return the label carried by one request that was sent."""
    body = transport.requests[index].body
    assert body is not None
    label: str = json.loads(body)["label"]
    return label


def test_an_instance_carries_this_tool_s_label_and_its_attempt(tmp_path: Path) -> None:
    transport = ScriptedTransport([ok(CREATED)])
    with started(tmp_path) as (run, _):
        made = create_labelled_instance(scripted_client(transport), run, 77, SHAPE)
        attempt = run.attempt
    assert is_ours(attempt.label)
    assert parse_label(attempt.label) == attempt.attempt_id
    assert sent_label(transport, 0) == attempt.label == made.target.label


def test_a_plain_success_leaves_the_attempt_confirmed(tmp_path: Path) -> None:
    transport = ScriptedTransport([ok(CREATED)])
    with started(tmp_path) as (run, bound):
        made = create_labelled_instance(scripted_client(transport), run, 77, SHAPE)
    assert made.target.identity.native_id == "4242"
    assert made.attempt_id == run.attempt.attempt_id
    assert status_of(bound, made.attempt_id or "") is AttemptStatus.CONFIRMED


def watch(
    bound: Bound, attempt_id: str, seen: list[tuple[AttemptStatus, Quote]]
) -> Callable[[], None]:
    """Return a check reading the attempt from a fresh snapshot."""

    def check() -> None:
        with viewed(bound.root) as db:
            attempt = read_attempt(db, attempt_id)
        seen.append((attempt.status, attempt.quote))

    return check


def test_the_attempt_is_written_down_before_the_call_is_made(tmp_path: Path) -> None:
    seen: list[tuple[AttemptStatus, Quote]] = []
    with started(tmp_path) as (run, bound):
        check = watch(bound, run.attempt.attempt_id, seen)
        transport = Probed([ok(CREATED)], check)
        create_labelled_instance(scripted_client(transport), run, 77, SHAPE)
    assert seen == [(AttemptStatus.UNCONFIRMED, INSTANCE)]
