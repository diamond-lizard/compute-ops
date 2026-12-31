#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_cleanup_line_ready.py
"""A rental already recorded as ready is not called failed, nor to be deleted."""

from functools import partial
from typing import TYPE_CHECKING

import pytest
from held_interrupt_rig import rigged
from held_interrupt_support import CONTINUES
from local_failure_support import FULL
from name_support import FREE_NAMES
from rent_delivery_support import plan_of
from rental_selection_market_support import selection_ports
from rental_selection_terms_support import ASK
from test_cleanup_completed_then_failed import complete_then

from compute_ops.core.rent_delivery_guard import guarded
from compute_ops.core.rent_delivery_stages import first_quote
from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.rent_flow import Flow
from compute_ops.core.rental_start import begin_locked_rental
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from pathlib import Path

pytest_plugins = ("sigint_fixtures",)
pytestmark = pytest.mark.usefixtures("default_sigint")

LINE = (
    f"{FULL}. Already recorded as ready: instance vast:4242. Nothing of this "
    "rental is deleted; compute-ops settles its records. Ctrl-C now: one press "
    "does not stop this, a second one does."
)


def test_a_ready_rental_is_only_settled(tmp_path: Path) -> None:
    site, ports, steps, port = rigged(tmp_path, {"account check": 1})
    plan = plan_of(site, ASK)
    selection, first = selection_ports(site.market, site), first_quote(plan)
    start = partial(
        begin_locked_rental,
        access=site.access,
        proof=plan.proof,
        policy=plan.policy,
        first=first,
        check=lambda: None,
        names=FREE_NAMES,
        expected=plan.observed,
    )
    with writer(site.access.root) as owner, start(owner) as (run, _):
        flow = Flow(run, site.access, selection, ports, plan, first, plan)
        done = guarded(flow, partial(complete_then, flow, run, OSError(FULL)))
    assert (done.status, done.held_back, port.sends) == (Status.READY, True, [])
    said = [line for line in steps.seen if "Ctrl-C" in line]
    assert said == [LINE, CONTINUES]
    assert steps.seen.index(LINE) < steps.seen.index("account check")
