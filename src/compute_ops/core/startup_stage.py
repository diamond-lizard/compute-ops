#!/usr/bin/env python3
# Imported by rental readiness: the startup of a new instance up to its pinned key.
"""One budget covers the endpoint lookup, startup, SSH and the pin."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.readiness_deadlines import Deadline, timely
from compute_ops.core.readiness_pin import bootstrap_pin
from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.core.startup_errors import InstanceStartupFailedError

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.readiness_deadlines import ReadinessPorts
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.ssh_target import SshTarget

type Unstarted = InstanceStartupFailedError | InstanceNeverReadyError


def unheard(_error: Unstarted) -> None:
    """Tell nobody how a startup ended."""


def _endpoint(
    instance: Resource,
    target: Callable[[Waiting], SshTarget],
    ports: ReadinessPorts,
    waiting: Waiting,
    stage: Deadline,
) -> SshTarget:
    """Resolve the endpoint inside the stage budget; a late answer is discarded."""
    found = timely(stage, lambda left: target(replace(waiting, timeout_seconds=left)))
    if found is None:
        detail = "its endpoint was not resolved before the deadline"
        ref, said = instance.target.identity, ports.boot.said()
        raise InstanceNeverReadyError(ref, stage.seconds, detail, said=said)
    return found


def start_and_pin(  # noqa: PLR0913, PLR0917
    run: RentalRun,
    instance: Resource,
    target: Callable[[Waiting], SshTarget],
    ports: ReadinessPorts,
    seconds: int,
    unstarted: Callable[[Unstarted], None],
) -> None:
    """Reach the instance and pin its key within ``seconds``.

    ``unstarted`` is told of a startup which the provider reports as failed or
    which outlasts the limit, before the error is raised.
    """
    waiting = replace(ports.waiting, timeout_seconds=seconds)
    stage = Deadline(waiting.timeout_seconds, waiting.clock)
    try:
        found = _endpoint(instance, target, ports, waiting, stage)
        bootstrap_pin(run, instance, found, ports.boot, waiting, stage)
    except (InstanceStartupFailedError, InstanceNeverReadyError) as error:
        if isinstance(error, InstanceNeverReadyError):  # its bound may be the rest
            ref = qualified(instance.target.identity)
            error.cause = (
                "; startup stage timed out: no working SSH with a recorded host key "
                f"on {ref} within {seconds}s{error.cause}"
            )
        unstarted(error)
        raise
