#!/usr/bin/env python3
# Check a rent during restoration recovery is refused even with advance consent.
"""The delivery ports fail the test if used and no question may be asked."""

from typing import TYPE_CHECKING, Never

import pytest
from destroy_recovery_support import restore
from destroy_support import site
from fake_terminal import unexpected_prompt
from fake_waiting import FakeClock, instant_waiting
from name_support import FREE_NAMES
from readiness_fakes import World, ports_for
from rent_preview_support import REQUEST, Scene

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.rent import rent
from compute_ops.core.rent_delivery_types import DeliveryPorts
from compute_ops.core.rent_types import Askers, RentPorts
from compute_ops.core.rental_selection_types import SelectionError
from compute_ops.core.retry_quit_choice import Terminal

if TYPE_CHECKING:
    from pathlib import Path


def _never(*_: object) -> Never:
    message = "A rent during recovery reached a provider call"
    raise AssertionError(message)


def test_advance_consent_rents_nothing_during_recovery(tmp_path: Path) -> None:
    place = site(tmp_path)
    restore(place)
    scene = Scene(place.access, place.bound.account)
    wait, ready = instant_waiting(FakeClock()), ports_for(World(), _never)
    args = (_never, _never, scene.lookup, wait, lambda *_: ready, ready.boot.reader)
    delivery = DeliveryPorts(*args, _never, _never, FREE_NAMES)
    ports = RentPorts(scene.preflight(), delivery, _never)
    consent = Confirmation(given_in_advance=True, ask=unexpected_prompt)
    nobody = Terminal(unexpected_prompt, None, None)
    askers = Askers(consent, nobody, nobody)
    with pytest.raises(SelectionError, match="Restoration recovery is active"):
        rent(scene.access, REQUEST, ports, askers)
