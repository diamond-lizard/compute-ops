#!/usr/bin/env python3
# Make one rental ready: trusted SSH first, then any attachment, then completion.
"""Each durable fact is its own short guarded step; no guard spans a probe."""

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING

from compute_ops.core.attachment_readiness import verify_mount
from compute_ops.core.readiness_deadlines import Deadline, timely
from compute_ops.core.readiness_pin import bootstrap_pin, judge_pin
from compute_ops.core.readiness_terms import mount_target, read_terms
from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.core.state import completion
from compute_ops.core.state.schema import StateError
from compute_ops.core.usable_known_hosts import PinLookup

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.readiness_deadlines import ReadinessPorts
    from compute_ops.core.readiness_terms import ReadinessTerms
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.readiness import Readiness
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.ssh_target import SshTarget


def _mount(
    run: RentalRun, instance: Resource, ports: ReadinessPorts, terms: ReadinessTerms
) -> None:
    """Verify the attachment under the saved pin, then commit the evidence alone."""
    target = mount_target(terms, instance.target.identity)
    if target is None:
        return
    stage = Deadline(target.seconds, ports.waiting.clock)
    lookup = PinLookup(run.owner.root, run.proof, ports.boot.reader)
    first = judge_pin(ports.resolve, lookup, stage, target)
    guest = partial(ports.guest.observe, first[0], first[1], target.mount_path)
    level = verify_mount(ports.volumes, guest, target, ports.waiting, stage)
    judge_pin(ports.resolve, lookup, stage, target, first)
    path = target.mount_path
    seen = completion.MountEvidence(target.instance, target.volume, path, level)
    at = run.clock()
    with run.step(at) as db:
        completion.record_mount(db, run.proof, terms.facts.attempt_id, seen, at)


def _endpoint(
    instance: Resource,
    target: Callable[[Waiting], SshTarget],
    waiting: Waiting,
    stage: Deadline,
) -> SshTarget:
    """Resolve the endpoint inside the stage budget; a late answer is discarded."""
    found = timely(stage, lambda left: target(replace(waiting, timeout_seconds=left)))
    if found is None:
        detail = "its endpoint was not resolved before the deadline"
        raise InstanceNeverReadyError(instance.target.identity, stage.seconds, detail)
    return found


def ready_rental(
    run: RentalRun,
    instance: Resource,
    target: Callable[[Waiting], SshTarget],
    ports: ReadinessPorts,
) -> Readiness:
    """Run readiness once from its start; never resume interrupted SSH or mounts.

    One readiness budget covers the endpoint lookup, startup, SSH and the pin.
    """
    attempt, root = instance.attempt_id or "", run.owner.root
    run.owner.require_root(root)
    if attempt != run.attempt.attempt_id:
        message = "The instance was not created by this run's attempt"
        raise StateError(message)
    terms = read_terms(root, attempt)
    facts = terms.facts
    if (facts.op_id, facts.instance) != (run.attempt.op_id, instance.target.identity):
        message = "The readiness record is not this run's rental instance"
        raise StateError(message)
    if facts.completed_at is not None:
        return facts
    run.owner.activity.require_current(facts.op_id)
    if not facts.ready:
        if any(x is not None for x in (facts.ssh_at, facts.pin_at, facts.endpoint)):
            message = "Readiness was interrupted; recover_rental decides what is left"
            raise StateError(message)
        waiting = replace(ports.waiting, timeout_seconds=terms.readiness_timeout_s)
        stage = Deadline(waiting.timeout_seconds, waiting.clock)
        found = _endpoint(instance, target, waiting, stage)
        bootstrap_pin(run, instance, found, ports.boot, waiting, stage)
        _mount(run, instance, ports, read_terms(root, attempt))
    proven, at = read_terms(root, attempt).facts, run.clock()
    with run.step(at) as db:
        completion.complete_rental(db, run.proof, attempt, at)
    return replace(proven, completed_at=at)  # no read can fail after the commit
