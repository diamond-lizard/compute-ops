#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_startup_failure.py
"""Which reports end a startup, and for how long an error message must last."""

import pytest

from compute_ops.core.startup_errors import InstanceStartupFailedError
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.vast.startup_failure import StartupJudge, StartupJudges

ONE, OTHER = ResourceId("vast", "4242"), ResourceId("vast", "4243")
OBSERVED = "docker_build() error writing dockerfile"


def fails(judge: StartupJudge, now: float, status: str, message: str) -> str:
    with pytest.raises(InstanceStartupFailedError) as raised:
        judge.judge(now, status, message)
    return raised.value.cause


@pytest.mark.parametrize(
    "status", ["exited", "unknown", "offline", "error", "failed", "Exited", "ERROR"]
)
def test_a_fatal_status_ends_the_startup_at_once(status: str) -> None:
    assert f"(status {status})" in fails(StartupJudge(ONE), 0.0, status, "")


@pytest.mark.parametrize(
    "message", [OBSERVED, "Error: no space", "ERROR", "pull error.", "error-prone"]
)
def test_the_word_error_ends_the_startup_once_it_has_lasted(message: str) -> None:
    judge = StartupJudge(ONE)
    judge.judge(100.0, "loading", message)
    judge.judge(129.9, "loading", message)
    assert f"(status loading: {message})" in fails(judge, 130.0, "loading", message)


@pytest.mark.parametrize(
    ("status", "message"),
    [
        ("loading", "2 errors"),
        ("loading", "terror"),
        ("loading", "error_code 7"),
        ("loading", "pulling"),
        ("loading", ""),
        ("", ""),
        ("running", OBSERVED),
        ("Running", OBSERVED),
        ("stopped", ""),
    ],
)
def test_other_reports_never_end_the_startup(status: str, message: str) -> None:
    judge = StartupJudge(ONE)
    for now in (0.0, 30.0, 3000.0):
        judge.judge(now, status, message)


@pytest.mark.parametrize(
    ("status", "message"), [("loading", "pulling"), ("running", OBSERVED)]
)
def test_a_read_which_clears_the_error_starts_the_time_again(
    status: str, message: str
) -> None:
    judge = StartupJudge(ONE)
    judge.judge(0.0, "loading", OBSERVED)
    judge.judge(20.0, status, message)
    judge.judge(40.0, "loading", OBSERVED)
    judge.judge(60.0, "loading", OBSERVED)
    fails(judge, 70.0, "loading", OBSERVED)


def test_the_error_text_may_change_meanwhile() -> None:
    judge = StartupJudge(ONE)
    judge.judge(0.0, "loading", "error one")
    judge.judge(15.0, "creating", "Error two")
    assert "error three" in fails(judge, 30.0, "", "error three")


def test_each_instance_has_its_own_time_and_keeps_it() -> None:
    judges = StartupJudges()
    judges.of(ONE).judge(0.0, "loading", OBSERVED)
    judges.of(OTHER).judge(30.0, "loading", OBSERVED)
    fails(judges.of(ONE), 30.0, "loading", OBSERVED)


def test_a_held_report_is_judged_once_and_only_when_ruled_on() -> None:
    judge = StartupJudge(ONE)
    judge.rule(lambda: 0.0)
    judge.hold("exited", "")
    with pytest.raises(InstanceStartupFailedError):
        judge.rule(lambda: 0.0)
    judge.rule(lambda: 0.0)
