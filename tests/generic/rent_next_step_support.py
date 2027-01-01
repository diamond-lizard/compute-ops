#!/usr/bin/env python3
# Imported by test_rent_next_step: settle an unready delivery and word its step.
"""Real state and cleanup; the provider is scripted and nobody is at a terminal."""

from io import StringIO
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

from create_attempt_support import LOST
from destroy_resume_support import KindPort
from fake_waiting import FakeClock, instant_waiting
from rent_delivery_support import Site, plan_of
from test_rent_delivery import go

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.deletion_port import Sent
from compute_ops.core.rent_stop import settle
from compute_ops.core.rent_types import Askers
from compute_ops.core.retry_quit_choice import Terminal
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rent_delivery_types import Delivery
    from compute_ops.core.rent_stop import Arguments

READS = (
    "`compute-ops status` and `compute-ops reconcile` show what is recorded and "
    "listed, and change nothing."
)


def said(site: Site, delivery: Delivery) -> str:
    """Return the whole report; the retry question cannot be asked."""
    request = SimpleNamespace(waiting=instant_waiting(FakeClock()))
    ports = SimpleNamespace(sessions=lambda _: None)
    nobody = Terminal(input_stream=StringIO())
    askers = Askers(Confirmation(), nobody, nobody)
    args = cast("Arguments", (site.access, request, ports, askers))
    return settle(args, delivery).detail


def step(site: Site, removal: str = "") -> str:
    """Word the one line expected for the instance attempt which was sent."""
    sent = site.instance_orders[0].attempt
    return (
        "Next step: search the Vast console for an instance with label "
        f"{sent.label}, including stopped ones. {READS}{removal} For the instance "
        f"creation of attempt {sent.attempt_id}: 'compute-ops forget "
        f"--rental-attempt {sent.attempt_id}' releases it once complete listings "
        "show nothing with its label"
    )


def steps(text: str) -> list[str]:
    """Pick out the next-step lines of a report."""
    return [line for line in text.splitlines() if line.startswith("Next step:")]


def left_over(folder: Path) -> tuple[Site, Delivery]:
    """Find nothing for the instance, but be refused the fresh volume's delete."""
    port = KindPort([Presence.LIVE], [Sent(Reply.REFUSED)])
    site = Site(parent=folder, port=port, instances=[LOST])
    delivery = go(site, plan_of(site))
    assert delivery.cleanup is not None
    assert (delivery.cleanup.ticket, port.sends) == (None, [("volume", "0011")])
    return site, delivery
