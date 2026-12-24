#!/usr/bin/env python3
# Script the vast.ai account and the narrated waits that readiness tests share.
"""One scripted instance, reported as often and as differently as a test needs."""

import json
from typing import TYPE_CHECKING

from fake_client import scripted_client
from fake_ssh import ScriptedSsh, target
from fake_transport import ScriptedTransport, ok

from compute_ops.core.instance_access import Access
from compute_ops.core.progress_preference import ProgressPreference
from compute_ops.core.waiting import Waiting

if TYPE_CHECKING:
    from fake_terminal import FakeTerminal
    from fake_waiting import FakeClock

    from compute_ops.providers.vast.vast_client import VastClient


def account(state: str = "running", answers: int = 12) -> VastClient:
    """Return a client reporting one instance state, as often as it is asked."""
    body = json.dumps({"instances": {"id": 4242, "actual_status": state}})
    return scripted_client(ScriptedTransport([ok(body) for _ in range(answers)]))


def account_reports(*reports: tuple[str, str], repeats: int = 1) -> VastClient:
    """Return a client reporting each state-and-diary pair, last one held."""
    bodies = [
        ok(
            json.dumps(
                {
                    "instances": {
                        "id": 4242,
                        "actual_status": state,
                        "status_msg": message,
                    }
                }
            )
        )
        for state, message in reports
        for _ in range(repeats)
    ]
    return scripted_client(ScriptedTransport(bodies))


def account_states(*states: str) -> VastClient:
    """Return a client reporting each state once, its diary left empty."""
    return account_reports(*((state, "") for state in states))


def account_gone() -> VastClient:
    """Return a client whose detail read and complete listing both omit it."""
    listing = '{"instances": [], "total_instances": 0, "next_token": null}'
    answers = [ok('{"instances": null}'), ok(listing)]
    return scripted_client(ScriptedTransport(answers))


def access_to(transport: ScriptedSsh) -> Access:
    """Return everything needed to reach the instance in these tests."""
    return Access(transport=transport, target=target())


def narrated(clock: FakeClock, terminal: FakeTerminal, timeout: float) -> Waiting:
    """Return a bounded wait that narrates onto a fake terminal."""
    return Waiting(
        timeout_seconds=timeout,
        interval_seconds=10.0,
        progress=ProgressPreference(stream=terminal),
        clock=clock.read,
        sleep=clock.sleep,
    )
