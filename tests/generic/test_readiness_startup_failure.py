#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_readiness_startup_failure.py
"""A startup the provider reports as failed ends its wait before the bound."""

import json
from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_ssh import ScriptedSsh, unreachable
from fake_transport import ScriptedTransport, ok
from fake_waiting import FakeClock, instant_waiting
from readiness_support import access_to
from unheeded_support import unheeded

from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.core.startup_errors import InstanceStartupFailedError
from compute_ops.providers.vast.readiness import wait_until_ready

if TYPE_CHECKING:
    from compute_ops.providers.vast.http_types import HttpResponse

BROKEN: dict[str, object] = {"actual_status": "loading", "status_msg": "error x"}
CLEAR: dict[str, object] = {"actual_status": "loading", "status_msg": "pulling"}


def shown(record: dict[str, object]) -> HttpResponse:
    return ok(json.dumps({"instances": {"id": 4242, **record}}))


def wait(
    clock: FakeClock,
    answers: list[HttpResponse],
    ssh: ScriptedSsh,
) -> None:
    client = scripted_client(ScriptedTransport(answers))
    waiting = instant_waiting(clock, 100.0)
    wait_until_ready(client, access_to(ssh), waiting, unheeded)


@pytest.mark.parametrize("status", ["exited", "unknown", "offline", "error", "failed"])
def test_a_fatal_status_ends_the_wait_before_ssh_is_tried(status: str) -> None:
    clock = FakeClock()
    with pytest.raises(InstanceStartupFailedError):
        wait(clock, [shown({"actual_status": status})], ScriptedSsh())
    assert clock.slept == []


@pytest.mark.parametrize(
    "record",
    [{"actual_status": None}, {}, {"actual_status": 7}, {"status_msg": 7}],
    ids=["null", "missing", "number", "no-text-message"],
)
def test_a_status_which_is_not_text_is_not_unknown(
    record: dict[str, object],
) -> None:
    clock = FakeClock()
    with pytest.raises(InstanceNeverReadyError):
        wait(clock, [shown(record)] * 10, ScriptedSsh([unreachable()]))
    assert clock.slept == [10.0] * 10


@pytest.mark.parametrize(
    ("records", "slept"),
    [
        ([BROKEN] * 4, 3),
        ([BROKEN, BROKEN, CLEAR, BROKEN, BROKEN, BROKEN, BROKEN], 6),
        ([{"status_msg": "Error: no space"}] * 4, 3),
    ],
    ids=["lasting", "cleared-once", "no-status"],
)
def test_a_lasting_error_message_ends_the_wait(
    records: list[dict[str, object]], slept: int
) -> None:
    clock = FakeClock()
    answers = [shown(record) for record in records]
    with pytest.raises(InstanceStartupFailedError):
        wait(clock, answers, ScriptedSsh([unreachable()]))
    assert clock.slept == [10.0] * slept
