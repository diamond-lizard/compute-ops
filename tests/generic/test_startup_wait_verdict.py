#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_startup_wait_verdict.py
"""When a startup wait judges what it read, and that a late reply never is."""

from typing import TYPE_CHECKING, Never

import pytest
from fake_client import scripted_client
from fake_ssh import ScriptedSsh
from fake_transport import ScriptedTransport, ok
from fake_waiting import FakeClock, instant_waiting
from readiness_support import access_to
from unheeded_support import unheeded

from compute_ops.core.readiness_deadlines import Deadline
from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.core.startup_errors import InstanceStartupFailedError
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.vast.readiness import wait_until_ready
from compute_ops.providers.vast.startup_failure import StartupJudge
from compute_ops.providers.vast.startup_wait import wait_for_target

if TYPE_CHECKING:
    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

INSTANCE = ResourceId("vast", "4242")


@pytest.mark.parametrize(
    ("spend", "fails", "raised", "judgements"),
    [
        (0.0, True, RuntimeError, 1),
        (0.0, False, ValueError, 1),
        (30.0, True, ValueError, 0),
    ],
    ids=["verdict-wins", "nothing-to-say", "late"],
)
def test_a_failing_look_is_judged_unless_its_reply_is_late(
    spend: float, raised: type[Exception], judgements: int, *, fails: bool
) -> None:
    clock, judged = FakeClock(), []

    def look() -> Never:
        clock.now += spend
        raise ValueError

    def verdict() -> None:
        judged.append(clock.now)
        if fails:
            raise RuntimeError

    waiting = instant_waiting(clock, 25.0)
    with pytest.raises(raised):
        wait_for_target(look, INSTANCE, waiting, judged=verdict)
    assert len(judged) == judgements


def test_a_report_which_arrives_after_the_stage_is_not_judged() -> None:
    clock, judge = FakeClock(), StartupJudge(INSTANCE)
    stage = Deadline(10.0, clock.read)
    clock.now += 10.0
    judge.judge_unless_late(stage, "exited", "")
    with pytest.raises(InstanceStartupFailedError):
        judge.judge_unless_late(Deadline(10.0, clock.read), "exited", "")


def test_a_late_failing_reply_in_the_ssh_wait_is_discarded() -> None:
    clock = FakeClock()

    class Late(ScriptedTransport):
        def send(self, request: HttpRequest) -> HttpResponse:
            clock.now += 200.0
            return super().send(request)

    body = '{"instances": {"id": 4242, "actual_status": "exited"}}'
    client = scripted_client(Late([ok(body)]))
    waiting = instant_waiting(clock, 100.0)
    with pytest.raises(InstanceNeverReadyError):
        wait_until_ready(client, access_to(ScriptedSsh()), waiting, unheeded)
