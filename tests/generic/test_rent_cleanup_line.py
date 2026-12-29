#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_cleanup_line.py
"""One line comes before the first cleanup request and says what Ctrl-C does."""

import signal
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from create_attempt_support import LOST
from held_interrupt_rig import delivered, mismatch, rigged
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

    from compute_ops.providers.base.ssh_target import SshTarget

pytest_plugins = ("sigint_fixtures",)
pytestmark = pytest.mark.usefixtures("default_sigint")

LINE = (
    "Rental startup ended: {}. compute-ops now tries to delete what this rental "
    "created: {}. Ctrl-C now: {}, and what is not yet deleted may then keep billing."
)
HELD = "one press does not stop this, a second one does"
NEXT = "the next press stops this"
ALL = "instance vast:4242, volume vast:0011"
REFUSED = ProviderFailure(FailureCause.OTHER, RejectionCertainty.PROVEN_REJECTED)


def lines(seen: list[str]) -> list[str]:
    return [line for line in seen if line.startswith("Rental startup ended")]


def test_a_failed_rental_says_so_once_before_the_account_check(
    tmp_path: Path,
) -> None:
    site, ports, steps, _ = rigged(tmp_path, {}, world=mismatch())
    delivered(site, ports)
    why = "AttachmentRejectedError: the instance did not become ready"
    line = LINE.format(why, ALL, HELD)
    assert lines(steps.seen) == [line]
    order = [steps.seen.index(x) for x in (line, "account check", "delete instance")]
    assert order == sorted(order)


def test_a_refused_instance_create_names_only_the_new_volume(tmp_path: Path) -> None:
    refusal = ProviderCallError(REFUSED, "refused")
    site, ports, steps, port = rigged(tmp_path, {}, instances=[refusal])
    done = delivered(site, ports)
    why = "the provider refused the create (other)"
    line = LINE.format(why, "volume vast:0011", HELD)
    assert (done.status, port.sends) == (Status.REFUSED, BOTH[1:])
    assert lines(steps.seen) == [line]
    assert steps.seen.index(line) < steps.seen.index("account check")


def test_an_unresolved_create_is_named_by_its_label(tmp_path: Path) -> None:
    site, ports, steps, _ = rigged(tmp_path, {}, instances=[LOST])
    delivered(site, ports)
    label = site.instance_orders[0].attempt.label
    unknown = f"any instance with label {label} (no ID is known), volume vast:0011"
    why = "the instance create is unresolved"
    assert lines(steps.seen) == [LINE.format(why, unknown, HELD)]


def _interrupted(*_: object) -> SshTarget:
    signal.raise_signal(signal.SIGINT)
    message = "SIGINT did not raise"
    raise AssertionError(message)


def test_the_operators_interrupt_says_that_the_next_press_stops(
    tmp_path: Path,
) -> None:
    site, ports, steps, port = rigged(tmp_path, {})
    done = delivered(site, replace(ports, target=_interrupted))
    assert (done.status, done.held_back) == (Status.INTERRUPTED, False)
    assert port.sends == BOTH
    line = LINE.format("interrupted by the operator", ALL, NEXT)
    assert lines(steps.seen) == [line]
    assert steps.seen.index(line) < steps.seen.index("account check")
