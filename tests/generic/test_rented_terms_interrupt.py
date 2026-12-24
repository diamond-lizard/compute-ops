#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rented_terms_interrupt.py
"""An interrupt while warning finds the instance already recorded as seen."""

from dataclasses import replace
from typing import TYPE_CHECKING, Never

from fake_terminal import FakeTerminal, unexpected_prompt
from fake_waiting import instant_waiting
from rental_selection_terms_support import ASK
from rented_terms_support import DIFFERING, DISK, PRICE, UNDO, Reporting, warnings
from sighting_support import seen_ids, unseen
from vast_rental_adapter_support import Rig

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.rent import rent
from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.rent_types import Askers, RentRequest
from compute_ops.core.retry_quit_choice import Terminal
from compute_ops.providers.vast.rental_adapter import rental_ports
from compute_ops.providers.vast.rental_adapter_runtime import Runtime

if TYPE_CHECKING:
    from pathlib import Path


def interrupted(_warning: str) -> Never:
    raise KeyboardInterrupt


def test_the_sighting_is_saved_before_the_warning(tmp_path: Path) -> None:
    wire = Reporting(DIFFERING)
    rig = Rig(tmp_path, wire=wire)
    wiring = rig.wiring()
    run = Runtime(wiring.client, wiring.verify, rig.access.root)
    bound = run.bound(rig.access)
    ports = rental_ports(wiring, run, bound)
    # No deletion session, so cleanup sends nothing and reads no instance.
    held = replace(ports.delivery, warn=interrupted, session=lambda _: None)
    said = Confirmation(given_in_advance=True, input_stream=FakeTerminal())
    stop = Terminal(unexpected_prompt, None, FakeTerminal())
    request = RentRequest(ASK, instant_waiting(rig.clock), 1)
    asked = Askers(said, stop, stop)
    result = rent(bound, request, replace(ports, delivery=held), asked)
    done = result.delivery
    assert done is not None
    assert done.status is Status.INTERRUPTED
    assert (wire.reads, wire.sent("DELETE")) == (1, [])
    assert seen_ids(rig.access.root) == ["4242"]
    assert unseen(rig.access.root) == []
    assert done.terms_lines() == [PRICE + UNDO, DISK + UNDO]
    assert warnings(result.detail) == [PRICE + UNDO, DISK + UNDO]
