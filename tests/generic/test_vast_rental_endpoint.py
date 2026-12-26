#!/usr/bin/env python3
# Check the Vast endpoint helper: pending only when exact, and never late.
"""A present flaw or another instance is refused at once; a wait is paced and timed."""

from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_waiting import FakeClock, instant_waiting
from sighting_support import Sighted
from vast_rental_wire_support import HOST, NEW, PORT, Wire

from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.ssh_target import SshTarget
from compute_ops.providers.base.verified_account import VerifiedAccount
from compute_ops.providers.vast.rental_adapter_startup import pending_target
from compute_ops.providers.vast.startup_wait import wait_for_target
from compute_ops.providers.vast.vast_errors import VastApiError

if TYPE_CHECKING:
    from collections.abc import Callable

KEY, INSTANCE = Path("/keys/vast"), ResourceId("vast", str(NEW))
FULL: dict[str, object] = {"id": NEW, "ssh_host": HOST, "ssh_port": PORT}
PROOF, FOUND = VerifiedAccount("vast", "a:b", 1), SshTarget(INSTANCE, HOST, PORT, KEY)


def look(record: dict[str, object], proof: VerifiedAccount = PROOF) -> SshTarget | None:
    wire = Wire()
    wire.record = record
    return pending_target(scripted_client(wire), KEY, INSTANCE, proof, Sighted())


@pytest.mark.parametrize(
    ("record", "pending"),
    [
        ({"id": NEW}, True),
        ({**FULL, "ssh_host": None}, True),
        ({**FULL, "ssh_port": None}, True),
        ({**FULL, "id": NEW + 1}, False),
        ({"id": NEW + 1}, False),
        ({**FULL, "ssh_host": "Bad Host"}, False),
        ({**FULL, "ssh_port": "100"}, False),
        ({"id": NEW, "ssh_port": True}, False),
        ({**FULL, "ssh_user": "Operator"}, False),
        ({"id": NEW, "ssh_port": PORT, "ssh_user": "-oX"}, False),
    ],
)
def test_only_an_exact_record_lacking_host_or_port_is_pending(
    record: dict[str, object], *, pending: bool
) -> None:
    if pending:
        assert (look(record), look(FULL)) == (None, FOUND)
        return
    with pytest.raises((UnverifiedPinError, VastApiError)):
        look(record)


def test_another_providers_proof_refuses_before_any_read() -> None:
    with pytest.raises(UnverifiedPinError):
        look(FULL, VerifiedAccount("other", "a:b", 1))


def scripted(
    answers: list[SshTarget | None], spend: float = 0.0
) -> tuple[FakeClock, list[float], Callable[[], SshTarget | None]]:
    clock, looks = FakeClock(), []

    def peek() -> SshTarget | None:
        looks.append(clock.now - 1000.0)
        clock.now += spend
        return answers[min(len(looks), len(answers)) - 1]

    return clock, looks, peek


def test_the_wait_is_paced_and_never_looks_at_or_after_the_deadline() -> None:
    clock, looks, peek = scripted([None, None, FOUND])
    assert wait_for_target(peek, INSTANCE, instant_waiting(clock, 60.0)) == FOUND
    assert looks == [0.0, 10.0, 20.0]
    for spend, seen in [(0.0, [0.0, 10.0, 20.0]), (30.0, [0.0])]:
        clock, looks, peek = scripted([FOUND if spend else None], spend)
        with pytest.raises(InstanceNeverReadyError):
            wait_for_target(peek, INSTANCE, instant_waiting(clock, 25.0))
        assert looks == seen
