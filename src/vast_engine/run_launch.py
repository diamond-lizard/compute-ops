"""Launching a command on an instance so that it outlives the connection.

Once launched, a run has nothing further to do with the connection that started
it: it is detached from that session entirely, so the operator's link to the
instance can drop, or be closed deliberately, without the run noticing.

The local record is written before the launch rather than after it. A run that
started while the answer was being lost would otherwise be running unrecorded,
which is the one state nothing could recover from; a record whose launch then
failed merely reports, accurately, that the run never ran.
"""

from datetime import UTC, datetime

from vast_engine.instance_access import Access
from vast_engine.output_directory import prepare_output_location
from vast_engine.record_store import save_record
from vast_engine.restart_marker import read_marker
from vast_engine.run_errors import RunLaunchError
from vast_engine.run_ids import new_run_id
from vast_engine.run_spec import RunSpec, log_path
from vast_engine.run_workspace import RunWorkspace, refuse_paths_on_volume
from vast_engine.run_wrapper import wrapper_command
from vast_engine.state_records import RunRecord


def launch_run(
    access: Access,
    spec: RunSpec,
    workspace: RunWorkspace | None = None,
) -> RunRecord:
    """Launch a run on an instance and return the record kept of it.

    The restart marker is read first, and a failure to read it stops everything
    before anything is started: a run nobody could judge the outcome of
    afterwards is worse than a run that never began. A caller that has already
    staged files into a workspace of its own names it here, so the run's inputs
    and its bookkeeping share one identity.
    """
    workspace = workspace or RunWorkspace(new_run_id())
    refuse_paths_on_volume(
        (*workspace.paths, log_path(workspace, spec)),
        spec.volume_mount_path,
    )
    marker = read_marker(access)
    prepare_output_location(access, spec)
    record = record_launch(access, workspace.run_id, spec, marker)
    start(access, workspace, spec, marker)
    return record


def record_launch(
    access: Access,
    run_id: str,
    spec: RunSpec,
    marker: str,
) -> RunRecord:
    """Write down what this run was asked to do, before it is started.

    Kept locally so that a run whose outcome later cannot be determined can
    still be investigated without first reconnecting to the instance to
    remember what it was supposed to produce.
    """
    record = RunRecord(
        run_id=run_id,
        instance_vast_id=access.instance_vast_id,
        launched_at=datetime.now(UTC).isoformat(),
        requested=dict(spec.requested),
        restart_marker=marker,
    )
    save_record(access.state_dir, record)
    return record


def start(
    access: Access,
    workspace: RunWorkspace,
    spec: RunSpec,
    marker: str,
) -> None:
    """Start the wrapped command, detached from this connection."""
    command = wrapper_command(
        workspace,
        spec.command,
        spec.working_dir,
        log_path(workspace, spec),
        marker,
    )
    started = access.transport.launch_detached(access.target, command)
    if started.status != 0:
        raise RunLaunchError(
            workspace.run_id,
            access.instance_vast_id,
            started.stderr.strip(),
        )
