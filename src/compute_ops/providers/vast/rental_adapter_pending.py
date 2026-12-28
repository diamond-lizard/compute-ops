#!/usr/bin/env python3
# Imported by the rental adapter: wait for a new instance's endpoint.
"""Each look reads the exact instance anew; a failed startup ends the wait."""

from functools import partial
from typing import TYPE_CHECKING

from compute_ops.providers.vast.classified_reads import classified
from compute_ops.providers.vast.rental_adapter_startup import pending_target
from compute_ops.providers.vast.startup_wait import reporting, wait_for_target

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.rental_sighting import Sight
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.ssh_target import SshTarget
    from compute_ops.providers.vast.rental_adapter_runtime import Runtime
    from compute_ops.providers.vast.startup_failure import StartupJudge


def awaited_target(  # noqa: PLR0913
    run: Runtime,
    key: Path,
    instance: ResourceId,
    seen: Sight,
    waiting: Waiting,
    *,
    told: Callable[[str, str], None],
    judge: StartupJudge,
) -> SshTarget:
    """Return the endpoint once the instance's record names one.

    ``told`` gets the state and message of every look, and ``judge`` those of
    each look which showed the instance and whose reply was not late.
    """

    def look() -> SshTarget | None:
        return classified(
            lambda: pending_target(
                run.client,
                key,
                instance,
                run.fresh(),
                seen,
                told=told,
                shown=judge.hold,
            )
        )

    verdict = partial(judge.rule, waiting.clock)
    with reporting(lambda: judge.last):
        return wait_for_target(look, instance, waiting, judged=verdict)
