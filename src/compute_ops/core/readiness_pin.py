#!/usr/bin/env python3
# Trust a rental's first key, and judge its saved pin and live endpoint in time.
"""Bootstrap under a committed intent; later pin checks share one stage deadline."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core import pin_bootstrap
from compute_ops.core.checked_evidence import current_installation
from compute_ops.core.checked_pin import confirm_unchanged, verified_pin
from compute_ops.core.instance_access import Access
from compute_ops.core.openssh_options import HostKeyTrust
from compute_ops.core.readiness_deadlines import timely
from compute_ops.core.readiness_terms import AttachmentNotVerifiedError
from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.core.state.schema import StateError
from compute_ops.core.unverified_pin import UnverifiedPinError

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.checked_evidence import PinEvidence
    from compute_ops.core.readiness_deadlines import Deadline
    from compute_ops.core.readiness_terms import BootstrapPorts, MountTarget
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.pin_evidence import PinFile
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.usable_known_hosts import PinLookup
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.ssh_target import SshTarget

type Judged = tuple[SshTarget, PinEvidence]


def bootstrap_pin(  # noqa: PLR0913, PLR0917
    run: RentalRun,
    instance: Resource,
    target: SshTarget,
    ports: BootstrapPorts,
    waiting: Waiting,
    stage: Deadline,
) -> PinFile:
    """Trust the first key under a committed intent, all inside one deadline.

    ``stage`` started before the endpoint was resolved and is rechecked before
    each step. A late step closes the intent without trusting any key, and only
    then raises.
    """
    if target.instance != instance.target.identity:
        message = "The connection target is not the recorded instance"
        raise StateError(message)
    boot = pin_bootstrap.begin_bootstrap(run, instance, target.endpoint)
    transport = ports.transport_for(boot.known_hosts, HostKeyTrust.BOOTSTRAP)
    seen = None
    left = stage.remaining()
    if left > 0:
        ports.startup(Access(transport, target), replace(waiting, timeout_seconds=left))
    if not stage.expired():
        pin_bootstrap.record_connection(run, boot)
    if not stage.expired():
        seen = pin_bootstrap.read_bootstrap_pin(run, boot, ports.reader)
    if not pin_bootstrap.commit_bootstrap_pin(run, boot, seen, stage) or seen is None:
        detail = "the first key arrived after the deadline"
        raise InstanceNeverReadyError(
            target.instance, stage.seconds, detail, said=ports.said()
        )
    return seen


def judge_pin(
    resolve: Callable[[float], SshTarget],
    lookup: PinLookup,
    deadline: Deadline,
    target: MountTarget,
    before: Judged | None = None,
) -> Judged:
    """Resolve the endpoint now and judge the saved pin, only inside the deadline.

    The live target must be the promised instance. With no ``before`` the pin is
    proven against it; with it, target, key and installation must still be exactly
    what was proven. Any refusal propagates, and a late judgement is never used.
    """

    def judge(left: float) -> Judged:
        now = resolve(left)
        if now.instance != target.instance or (before and now != before[0]):
            message = "The resolved instance or endpoint is not the one verified"
            raise UnverifiedPinError(message)
        if before is None:
            return now, verified_pin(lookup, now, current_installation(lookup.root))
        confirm_unchanged(lookup, now, before[1])
        return before

    judged = timely(deadline, judge)
    if judged is None:
        raise AttachmentNotVerifiedError(target)
    return judged
