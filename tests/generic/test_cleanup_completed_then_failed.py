#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_cleanup_completed_then_failed.py
"""A rental whose completion is saved stays ready, whatever happens next."""

from functools import partial
from typing import TYPE_CHECKING

import pytest
from local_failure_support import FULL
from name_support import FREE_NAMES
from rent_delivery_support import Site, plan_of, ports_of
from rental_selection_market_support import selection_ports
from rental_selection_terms_support import ASK
from test_rent_delivery import deleter
from unheeded_support import unheeded

from compute_ops.core.create_attempt_types import Created
from compute_ops.core.readiness_terms import read_terms
from compute_ops.core.rent_delivery_guard import guarded
from compute_ops.core.rent_delivery_stages import first_quote
from compute_ops.core.rent_delivery_types import Delivery, Status
from compute_ops.core.rent_dispatch import make_instance
from compute_ops.core.rent_flow import Flow
from compute_ops.core.rental_readiness import ready_rental
from compute_ops.core.rental_sighting import sighting
from compute_ops.core.rental_start import begin_locked_rental
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rental_run import RentalRun


def complete_then(flow: Flow, run: RentalRun, error: BaseException) -> Delivery:
    """Create and complete the rental for real, then fail before returning."""
    made = make_instance(flow)
    assert isinstance(made, Created)
    ports, resource = flow.ports, made.resource
    flow.instance = resource
    target = sighting(run, ports.target, resource, unheeded)
    ready_rental(run, resource, target, ports.readiness(resource, unheeded))
    saved = read_terms(run.owner.root, run.attempt.attempt_id).facts
    assert saved.completed_at is not None
    raise error


@pytest.mark.parametrize(
    "error", [KeyboardInterrupt(), OSError(FULL)], ids=["interrupt", "error"]
)
def test_a_failure_right_after_completion_reports_ready_and_deletes_nothing(
    tmp_path: Path, error: BaseException
) -> None:
    site = Site(parent=tmp_path, port=deleter())
    plan, ports = plan_of(site, ASK), ports_of(site)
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
        done = guarded(flow, partial(complete_then, flow, run, error))
    assert site.port is not None
    assert (done.status, site.port.sends) == (Status.READY, [])
    assert "readiness was already complete" in done.detail
    assert "destroy" not in done.detail
    assert "did not become ready" not in done.detail
