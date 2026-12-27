#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_readiness_startup_grace.py
"""What the time an error message must last leaves room for, and what it counts."""

import json
from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_ssh import ScriptedSsh, ready, unreachable
from fake_transport import ScriptedTransport, ok
from fake_waiting import FakeClock, instant_waiting
from readiness_support import access_to, account_reports
from unheeded_support import unheeded

from compute_ops.core.startup_errors import InstanceStartupFailedError
from compute_ops.providers.vast.readiness import wait_until_ready
from compute_ops.providers.vast.startup_failure import StartupJudge

if TYPE_CHECKING:
    from compute_ops.providers.vast.http_types import HttpResponse

BROKEN = ("loading", "error x")


def test_an_unshown_instance_neither_ends_nor_restarts_the_time() -> None:
    seen = '{"instances": {"id": 4242, "actual_status": "loading", '
    broken = ok(seen + '"status_msg": "error x"}}')
    listing = '{"instances": [{"id": 4242}], "total_instances": 1, "next_token": null}'
    missed: list[HttpResponse] = [ok('{"instances": null}'), ok(listing)]
    client = scripted_client(ScriptedTransport([broken, *missed * 3, broken]))
    clock = FakeClock()
    access, waiting = access_to(ScriptedSsh([unreachable()])), instant_waiting(clock)
    with pytest.raises(InstanceStartupFailedError):
        wait_until_ready(client, access, waiting, unheeded)
    assert clock.slept == [10.0] * 4


def reply(native: int, status: str, message: str = "") -> HttpResponse:
    record = {"id": native, "actual_status": status, "status_msg": message}
    return ok(json.dumps({"instances": record}))


def test_a_record_naming_another_instance_does_not_end_the_wait() -> None:
    client = scripted_client(ScriptedTransport([reply(4243, "exited")]))
    access, waiting = access_to(ScriptedSsh([ready()])), instant_waiting(FakeClock())
    wait_until_ready(client, access, waiting, unheeded)


def test_a_record_naming_another_instance_does_not_restart_the_time() -> None:
    broken, other = reply(4242, *BROKEN), reply(4243, "running")
    client = scripted_client(ScriptedTransport([broken, other, other, broken]))
    clock = FakeClock()
    access, waiting = access_to(ScriptedSsh([unreachable()])), instant_waiting(clock)
    with pytest.raises(InstanceStartupFailedError):
        wait_until_ready(client, access, waiting, unheeded)
    assert clock.slept == [10.0] * 3


def test_ssh_answering_within_the_grace_succeeds() -> None:
    clock = FakeClock()
    ssh = ScriptedSsh([unreachable(), unreachable(), ready()])
    client = account_reports(BROKEN, repeats=3)
    wait_until_ready(client, access_to(ssh), instant_waiting(clock), unheeded)
    assert clock.slept == [10.0, 10.0]


def test_time_already_seen_by_an_earlier_wait_counts() -> None:
    clock = FakeClock()
    access = access_to(ScriptedSsh())
    judge = StartupJudge(access.instance)
    judge.judge(clock.now - 30.0, *BROKEN)
    waiting = instant_waiting(clock)
    with pytest.raises(InstanceStartupFailedError):
        wait_until_ready(
            account_reports(BROKEN), access, waiting, unheeded, judge=judge
        )
    assert clock.slept == []
