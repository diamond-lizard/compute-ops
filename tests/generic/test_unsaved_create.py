#!/usr/bin/env python3
# Check that a create that cannot be saved is still named, with make pytest.
"""The injected clock fails inside the save, as a crash between reply and commit."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from create_attempt_support import LOST, OK, Lookup, Sender, waiting
from readiness_fakes import INSTANCE as MADE
from rent_delivery_support import Site, plan_of, ports_of
from rental_selection_market_support import selection_ports
from unsaved_create_support import Clock, held, saved

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.rent_delivery import deliver
from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.state.locks import writer
from compute_ops.core.state.resources import Target
from compute_ops.core.unsaved_create import UnsavedCreateError
from compute_ops.providers.base.provider_observation import ExactMatch

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound

    from compute_ops.core.state.attempts import Attempt
    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.provider_observation import LookupResult


def made(bound: Bound, clock: Clock, *failures: BaseException) -> tuple[str, str, str]:
    """Create once, failing the save, and return what was raised and recorded."""
    with held(bound, clock) as run:
        sent = run.attempt

        def send(_attempt: Attempt, /) -> ResourceId:
            clock.failures.extend(failures)
            return OK

        with pytest.raises((UnsavedCreateError, KeyboardInterrupt)) as caught:
            create_attempt(run, send, Lookup([]), waiting()[0])
    text = " ".join([str(caught.value), *getattr(caught.value, "__notes__", [])])
    return text, sent.label, sent.attempt_id


@pytest.mark.parametrize("failure", [OSError("disk full"), KeyboardInterrupt()])
def test_a_failed_or_interrupted_save_names_and_keeps_the_instance(
    installed_bound: Bound, failure: BaseException
) -> None:
    text, label, attempt_id = made(installed_bound, Clock(), failure)
    assert "vast:31" in text
    assert label in text
    assert saved(installed_bound, attempt_id).candidate_id == "31"
    if isinstance(failure, OSError):
        assert "disk full" in text


def test_an_unwritable_state_hides_no_first_error(installed_bound: Bound) -> None:
    failures = (OSError("first"), OSError("second"))
    text, _, sent = made(installed_bound, Clock(), *failures)
    assert "first" in text
    assert "second" not in text
    assert saved(installed_bound, sent).candidate_id is None


def test_an_instance_found_by_label_is_named_when_unsaved(
    installed_bound: Bound,
) -> None:
    clock = Clock()
    with held(installed_bound, clock) as run:

        def seen(kind: ResourceKind, label: str) -> LookupResult[Target]:
            clock.failures.append(OSError("disk full"))
            return ExactMatch(Target(OK, kind, label))

        with pytest.raises(UnsavedCreateError, match="vast:31"):
            create_attempt(run, Sender([LOST]), Lookup([seen]), waiting()[0])


def test_an_interrupted_save_is_named_in_the_delivery(tmp_path: Path) -> None:
    site, clock = Site(parent=tmp_path, port=None), Clock()

    def arm() -> ResourceId:
        clock.failures.append(KeyboardInterrupt())
        return MADE

    site.instances = [arm]
    site.access = replace(site.access, clock=clock)
    plan = plan_of(site)
    with writer(site.bound.root) as owner:
        ports = selection_ports(site.market, site)
        done = deliver(owner, site.access, plan, ports, ports_of(site), None)
    assert done.status is Status.INTERRUPTED
    assert f"vast:{MADE.native_id}" in done.detail
    assert site.instance_orders[0].attempt.label in done.detail
