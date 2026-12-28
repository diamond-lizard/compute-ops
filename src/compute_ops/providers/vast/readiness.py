"""Wait for SSH to answer while narrating changes in provider readiness.

The wait is bounded and read-only; a startup the provider reports as failed ends
it before the bound. Host-key recording happens separately.
"""

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from compute_ops.core.native_ids import native_number
from compute_ops.core.pacing import remaining_delay
from compute_ops.core.readiness_checks import REFUSAL_RETRY_SECONDS, check_once
from compute_ops.core.readiness_deadlines import Deadline
from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.core.ssh_transport import Reachability
from compute_ops.providers.vast.forget_absence import not_shown
from compute_ops.providers.vast.instance_states import RUNNING, observed
from compute_ops.providers.vast.narration import Narration
from compute_ops.providers.vast.startup_failure import StartupJudge

if TYPE_CHECKING:
    from compute_ops.core.instance_access import Access
    from compute_ops.core.reported_terms import Report
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.vast.vast_client import VastClient

BOOTING: Final = "SSH refused the key while the instance starts; trying again"
RETRYING: Final = (
    "SSH refused the key; trying again for up to "
    f"{REFUSAL_RETRY_SECONDS:.0f}s, within the startup limit"
)


def wait_until_ready(  # noqa: PLR0913
    client: VastClient,
    access: Access,
    waiting: Waiting,
    heard: Report,
    narration: Narration | None = None,
    *,
    judge: StartupJudge | None = None,
) -> None:
    """Wait until the instance, which a read has already shown, answers.

    Raises rather than returning on every other outcome: a key still refused
    long after it was first refused on a running instance, a host key that has
    changed, an instance that a detail read and a complete listing both omit, a
    startup that the provider reports as failed, or a boot that simply never
    finished inside its bound. Pacing comes before each look, so the first look is
    immediate and no look starts, or is acted on, once the deadline has passed.
    ``heard`` is told the terms each look reports; ``narration`` and ``judge``
    carry on from an earlier wait for the same instance.
    """
    vast_id = native_number(access.instance.native_id)
    deadline = Deadline(waiting.timeout_seconds, waiting.clock)
    story = Narration() if narration is None else narration
    story.begin(access.instance.native_id, waiting)
    verdict = StartupJudge(access.instance) if judge is None else judge
    last: float | None = None
    detail = "nothing was seen at all"
    has_been_running = False
    refused_since: float | None = None
    refused = False  # whether the latest login attempt was refused
    while True:
        pause = remaining_delay(last, waiting.clock(), waiting.interval_seconds)
        pause = min(pause, deadline.remaining())
        if pause > 0:
            waiting.sleep(pause)
        if deadline.expired():
            break
        last = waiting.clock()
        report = observed(client, vast_id, heard, verdict.hold)
        if deadline.expired():
            break
        if report is None:
            detail = not_shown(client, vast_id)
            continue
        state, message = report
        story.report(waiting, state, message)
        has_been_running = has_been_running or state.lower() == RUNNING
        if deadline.expired():
            break
        verdict.rule(waiting.clock)
        probe = check_once(access, refused_since, waiting.clock)
        answered, detail = probe.outcome is Reachability.READY, probe.detail
        refused = probe.outcome is Reachability.REFUSED
        if answered and not deadline.expired():
            return
        if refused:
            first = waiting.clock() if has_been_running else None
            refused_since = first if refused_since is None else refused_since
            story.note(waiting, RETRYING if has_been_running else BOOTING)
        detail = "it answered only after the deadline" if answered else detail
    limit = waiting.timeout_seconds
    last_said = replace(verdict.last, login_refused=refused)
    raise InstanceNeverReadyError(access.instance, limit, detail, said=last_said)
