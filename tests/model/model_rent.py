#!/usr/bin/env python3
# Rent through the real services, cleaning up a failed rental in the same run.
"""A crash is an exception at the provider boundary, caught where a run would die."""

from contextlib import suppress
from dataclasses import replace
from typing import TYPE_CHECKING

from attempt_support import FRESH, INSTANCE, MOUNT, POLICY
from create_attempt_support import Lookup, waiting
from creation_support import first_for
from model_cleanup import sweep
from model_refusals import REFUSALS, refused
from name_support import begin_rental, checked
from rental_model_support import Killed
from state_support import ACCOUNT

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.create_attempt_types import Created, Unresolved
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from model_site import Site

    from compute_ops.core.create_attempt_types import CreateOutcome
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.rental import Rental


def _policy(site: Site, policy: str) -> Rental | None:
    if policy != "existing":
        return FRESH if policy == "fresh" else POLICY
    old = site.ledger.preexisting
    usable = [k for k in site.world.visible() if k[0] == "volume" and k in old]
    if not usable:
        return None
    existing = ResourceId("vast", usable[-1][1])
    return replace(POLICY, attachment=replace(MOUNT, existing=existing))


def _stages(
    site: Site, run: RentalRun, policy: Rental, replies: tuple[str, str]
) -> CreateOutcome:
    volume = None if policy.attachment is None else policy.attachment.existing
    for stage, reply in enumerate(replies if policy is FRESH else replies[1:]):
        if stage:
            run.dispatch(INSTANCE, checked())
        if reply == "unsent":
            # A hard kill between saving the attempt and sending it.
            site.ledger.uncertain.add(run.attempt.label)
            site.note("create unsent")
            raise Killed
        machine = run.attempt.quote.kind is ResourceKind.INSTANCE
        send = site.world.sender(reply, volume if machine else None)
        outcome = create_attempt(run, send, Lookup([site.world.look]), waiting()[0])
        site.note(f"create {reply}")
        if not isinstance(outcome, Created):
            break
        if not machine:
            volume = outcome.resource.target.identity
    return outcome


def _run(site: Site, policy: Rental, replies: tuple[str, str], *, clean: bool) -> None:
    access, first = site.access, first_for(policy)
    with begin_rental(access, ACCOUNT, policy, first, lambda: None) as (run, _):
        site.note("rent admitted")
        outcome = _stages(site, run, policy, replies)
        if clean and run.attempt.quote.kind is ResourceKind.INSTANCE:
            unclear = outcome if isinstance(outcome, Unresolved) else None
            sweep(site, run, unclear)


def rent(
    site: Site, policy: str, replies: tuple[str, str], *, clean: bool, fault: str
) -> None:
    """Admit one rental and create it; optionally clean it up in the same run."""
    chosen = _policy(site, policy)
    if chosen is None:
        return
    site.world.fault = fault
    if site.ledger.uncertain:
        site.note("I1 rent while a create is uncertain")
    try:
        with suppress(Killed):
            _run(site, chosen, replies, clean=clean)
    except REFUSALS as error:
        refused(site, "rent", error)
