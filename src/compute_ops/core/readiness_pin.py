#!/usr/bin/env python3
# Trust a rental's first key, and judge its saved pin and live endpoint in time.
"""Bootstrap under a committed intent; later pin checks share one stage deadline."""

from typing import TYPE_CHECKING

from compute_ops.core import pin_bootstrap
from compute_ops.core.checked_evidence import current_installation
from compute_ops.core.checked_pin import confirm_unchanged, verified_pin
from compute_ops.core.instance_access import Access
from compute_ops.core.openssh_options import HostKeyTrust
from compute_ops.core.readiness_deadlines import timely
from compute_ops.core.readiness_terms import AttachmentNotVerifiedError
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


def bootstrap_pin(
    run: RentalRun,
    instance: Resource,
    target: SshTarget,
    ports: BootstrapPorts,
    waiting: Waiting,
) -> PinFile:
    """Trust the first key under a committed intent; the startup wait runs unguarded."""
    if target.instance != instance.target.identity:
        message = "The connection target is not the recorded instance"
        raise StateError(message)
    boot = pin_bootstrap.begin_bootstrap(run, instance, target.endpoint)
    transport = ports.transport_for(boot.known_hosts, HostKeyTrust.BOOTSTRAP)
    ports.startup(Access(transport, target), waiting)
    pin_bootstrap.record_connection(run, boot)
    return pin_bootstrap.settle_bootstrap(run, boot, ports.reader)


def judge_pin(
    resolve: Callable[[], SshTarget],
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

    def judge(_: float) -> Judged:
        now = resolve()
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
