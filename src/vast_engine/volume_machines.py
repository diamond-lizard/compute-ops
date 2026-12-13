"""Where each workflow's reusable cache volume sits.

A persistent volume is bound to the machine it was created on and cannot
move, so which machine holds a workflow's volume decides where that
workflow could rent and still find its cache waiting. A search reports to
the operator rather than to either workflow alone, so machines are
reported with every workflow whose volume sits on them, and only volumes
vast.ai itself confirms are counted --- the local record is never the
final word on what exists.
"""

from collections.abc import Mapping, Sequence

from vast_engine.state_dir import Workflow, workflow_state_dir
from vast_engine.vast_client import VastClient
from vast_engine.volume_reuse import existing_volumes


def confirmed_cache_machines(
    client: VastClient,
    env: Mapping[str, str],
    workflows: Sequence[Workflow],
) -> dict[int, set[Workflow]]:
    """Return which machines hold a confirmed volume of each workflow."""
    found: dict[int, set[Workflow]] = {}
    for workflow in workflows:
        area = workflow_state_dir(env, workflow)
        for volume in existing_volumes(client, area):
            found.setdefault(volume.machine_id, set()).add(workflow)
    return found
