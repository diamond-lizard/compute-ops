"""Wait for SSH to answer while narrating changes in provider readiness.

The wait is bounded and read-only. Host-key recording happens separately.
"""

from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_number
from compute_ops.core.pacing import Pacer
from compute_ops.core.progress_preference import (
    ProgressPreference,
    destination,
    is_enabled,
)
from compute_ops.core.readiness_checks import check_once
from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.providers.vast.instance_states import (
    RUNNING,
    InstanceAbsentError,
    observed,
)

if TYPE_CHECKING:
    from compute_ops.core.instance_access import Access
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.vast.vast_client import VastClient

HEARTBEAT_SECONDS = 60.0


def wait_until_ready(client: VastClient, access: Access, waiting: Waiting) -> None:
    """Wait until the instance answers.

    Raises rather than returning on every other outcome: a key that was
    refused once the instance itself was up, a host key that has changed, or
    a boot that simply never finished inside its bound.
    """
    poll_until_ready(client, access, waiting)


def poll_until_ready(client: VastClient, access: Access, waiting: Waiting) -> None:
    """Look, wait, and look again until the instance answers or time runs out.

    The pacing comes before each look rather than after it, so that the very
    first look happens at once and every one after it is genuinely spaced out
    from the last.
    """
    vast_id = native_number(access.instance.native_id)
    pacer = Pacer(waiting.interval_seconds, waiting.sleep, waiting.clock)
    started = waiting.clock()
    detail = "nothing was seen at all"
    has_been_running = False
    seen: tuple[str, str] | None = None
    narrated_at = started - HEARTBEAT_SECONDS
    while True:
        pacer.wait()
        if waiting.clock() - started >= waiting.timeout_seconds:
            break
        report = observed(client, vast_id)
        if report is None:
            raise InstanceAbsentError(vast_id)
        state, message = report
        elapsed = mmss(waiting.clock() - started)
        frame = f"[{elapsed} / {mmss(waiting.timeout_seconds)}]"
        if (state, message) != seen:
            seen = (state, message)
            narrate(waiting.progress, f"{frame} {state} > {message}")
            narrated_at = waiting.clock()
        elif waiting.clock() - narrated_at >= HEARTBEAT_SECONDS:
            narrate(waiting.progress, f"{frame} no change")
            narrated_at = waiting.clock()
        has_been_running = has_been_running or state.lower() == RUNNING
        answered, detail = check_once(access, has_been_running=has_been_running)
        if answered:
            return
    raise InstanceNeverReadyError(access.instance, waiting.timeout_seconds, detail)


def mmss(seconds: float) -> str:
    """Render a stretch of time as minutes and seconds."""
    minutes, whole_seconds = divmod(int(seconds), 60)
    return f"{minutes:02d}:{whole_seconds:02d}"


def narrate(preference: ProgressPreference, line: str) -> None:
    """Say one narration line aloud, but only where someone watches."""
    if is_enabled(preference):
        print(line.rstrip(), file=destination(preference))
