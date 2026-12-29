#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_cleanup_line_unsure.py
"""Where nothing or perhaps nothing is deleted, the line does not say deletion."""

import signal
from typing import TYPE_CHECKING

import pytest
from held_interrupt_rig import delivered, rigged
from held_interrupt_support import CONTINUES
from readiness_fakes import World
from rent_delivery_support import plan_of
from rental_selection_terms_support import ASK
from test_rent_delivery import go
from test_rent_held_interrupt_edges import Dying

from compute_ops.core.rent_delivery_types import Status

if TYPE_CHECKING:
    from pathlib import Path

    from rent_delivery_support import Answer

    from compute_ops.providers.base.identity import ResourceId

pytest_plugins = ("sigint_fixtures",)
pytestmark = pytest.mark.usefixtures("default_sigint")


def _pressed_while_sending() -> ResourceId:
    signal.raise_signal(signal.SIGINT)
    message = "SIGINT did not raise"
    raise AssertionError(message)


def test_an_unresolved_create_says_that_nothing_is_deleted(tmp_path: Path) -> None:
    answers: list[Answer] = [_pressed_while_sending]
    site, ports, steps, port = rigged(tmp_path, {}, instances=answers)
    done = delivered(site, ports)
    label = site.instance_orders[0].attempt.label
    assert (done.status, port.calls) == (Status.INTERRUPTED, [])
    line = (
        "Rental startup ended: interrupted by the operator. The create is "
        "unresolved, so nothing is deleted now. May exist and bill: any instance "
        f"with label {label} (no ID is known), volume vast:0011. Ctrl-C now: the "
        "next press stops this."
    )
    assert [x for x in steps.seen if "Ctrl-C" in x] == [line]


def test_a_pending_host_key_is_checked_and_the_rental_kept(tmp_path: Path) -> None:
    fake = Dying()
    site, ports, steps, port = rigged(tmp_path, {}, world=World(fake=fake))
    try:
        done = go(site, plan_of(site, ASK), ports)
    except KeyboardInterrupt:
        pytest.fail("Ctrl-C stopped the cleanup")
    assert (fake.reads, port.sends) == (3, [])
    assert (done.status, done.held_back) == (Status.READY, True)
    line = (
        "Rental startup ended: Cannot read the pin file fingerprints; inspect the "
        "slot. compute-ops now checks the saved host key, then deletes or keeps "
        "the rental: instance vast:4242. Ctrl-C now: one press does not stop "
        "this, a second one does, and the rental may then keep billing."
    )
    assert [x for x in steps.seen if "Ctrl-C" in x] == [line, CONTINUES]
