#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_held_interrupt_windows.py
"""A press between a failed create and its cleanup loses neither of them."""

import signal
from typing import TYPE_CHECKING, cast

import pytest
from held_interrupt_rig import delivered, rigged
from held_interrupt_support import BOTH

from compute_ops.core.rent_delivery_types import Status
from compute_ops.providers.base.provider_failures import (
    FailureCause,
    ProviderFailure,
    RejectionCertainty,
)
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from pathlib import Path

pytest_plugins = ("sigint_fixtures",)
pytestmark = pytest.mark.usefixtures("default_sigint")

BEFORE = "interrupted by the operator; the failure before it: "


class Once:
    """Send SIGINT to Python's handler, which raises, the first time only."""

    done = False

    def press(self) -> None:
        """Press once."""
        if not self.done:
            self.done = True
            signal.raise_signal(signal.SIGINT)


class Gone(Once):
    """An ``offer_gone`` whose first test is interrupted: the wording tests it."""

    def __bool__(self) -> bool:
        """Press, then answer that the offer is not gone."""
        self.press()
        return False


class Cause(Once):
    """A failure cause whose first wording is interrupted."""

    value = "other"

    def __format__(self, _spec: str) -> str:
        """Press, then answer the cause's name."""
        self.press()
        return self.value


def test_a_press_while_an_earned_cleanup_is_worded_keeps_it(tmp_path: Path) -> None:
    failure = ProviderFailure(FailureCause.NETWORK, offer_gone=cast("bool", Gone()))
    lost = ProviderCallError(failure, "lost")
    site, ports, steps, port = rigged(tmp_path, {}, instances=[lost])
    done = delivered(site, ports)
    label = site.instance_orders[0].attempt.label
    assert (done.status, port.sends) == (Status.INTERRUPTED, BOTH[1:])
    assert done.cleanup is not None
    assert done.cleanup.ticket is not None
    line = (
        f"Rental startup ended: {BEFORE}the instance create is unresolved. "
        "compute-ops now tries to delete what this rental created: any instance "
        f"with label {label} (no ID is known), volume vast:0011. Ctrl-C now: the "
        "next press stops this, and what is not yet deleted may then keep billing."
    )
    assert [x for x in steps.seen if "Ctrl-C" in x] == [line]


def test_a_press_while_a_refusal_is_worded_keeps_its_failure(tmp_path: Path) -> None:
    cause = cast("FailureCause", Cause())
    failure = ProviderFailure(cause, RejectionCertainty.PROVEN_REJECTED)
    refusal = ProviderCallError(failure, "refused")
    site, ports, _, port = rigged(tmp_path, {}, instances=[refusal])
    done = delivered(site, ports)
    assert (done.status, port.sends) == (Status.INTERRUPTED, BOTH[1:])
    assert done.failure is failure
    assert f"{BEFORE}the provider refused the create (other)" in done.detail
