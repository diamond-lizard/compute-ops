#!/usr/bin/env python3
# Imported by the rental adapter: the startup of a new instance up to SSH.
"""The endpoint is read again first; a failed startup ends the wait at either read."""

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING

from compute_ops.core.readiness_deadlines import Deadline
from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.vast.classified_reads import classified
from compute_ops.providers.vast.readiness import wait_until_ready
from compute_ops.providers.vast.rental_adapter_recheck import seen_target
from compute_ops.providers.vast.startup_wait import reporting

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.instance_access import Access
    from compute_ops.core.reported_terms import Report
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.vast.narration import Narration
    from compute_ops.providers.vast.rental_adapter_runtime import Runtime
    from compute_ops.providers.vast.startup_failure import StartupJudge


def confirmed_startup(  # noqa: PLR0913
    run: Runtime,
    key: Path,
    access: Access,
    waiting: Waiting,
    *,
    report: Report,
    story: Narration,
    judge: StartupJudge,
) -> None:
    """Read the endpoint again, then wait for SSH in what is left of ``waiting``.

    Both reads are judged. An endpoint other than the one being bootstrapped is
    refused.
    """
    stage = Deadline(waiting.timeout_seconds, waiting.clock)
    with reporting(lambda: judge.last):
        found = seen_target(
            run.client,
            key,
            access.instance,
            run.fresh,
            waiting,
            report=report,
            shown=partial(judge.judge_unless_late, stage),
        )
    if found != access.target:
        message = "The instance endpoint is not the one being bootstrapped"
        raise UnverifiedPinError(message)
    left = stage.remaining()
    if left <= 0:
        detail = "the endpoint check used the whole startup budget"
        raise InstanceNeverReadyError(
            access.instance, stage.seconds, detail, said=judge.last
        )
    wait, client = replace(waiting, timeout_seconds=left), run.client
    classified(
        lambda: wait_until_ready(client, access, wait, report, story, judge=judge)
    )
