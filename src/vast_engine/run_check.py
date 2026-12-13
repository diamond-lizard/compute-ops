"""Asking what became of a run, separately from having launched it.

Checking is its own action, done whenever the operator wants and as often as
they like, and it never starts anything: a check that quietly relaunched a run
it could not account for could leave two of them running against one instance,
which nothing on that instance is able to notice.

The rules are stated here rather than left to be inferred, since the point of
the whole mechanism is that the answer is honest:

- a restart of the instance since the launch means undetermined, whatever else
  is found, because a restart could have ended the run at any point;
- an unchanged instance with a completion record means success or failure
  according to the status it recorded;
- an unchanged instance with a live process and no completion record means the
  run is still going;
- an unchanged instance with neither means failure: something ended the run
  before it could record anything.
"""

from vast_engine.instance_access import Access
from vast_engine.restart_marker import current_marker
from vast_engine.run_inspection import is_alive, read_completion
from vast_engine.run_outcomes import (
    RunReport,
    failed,
    in_progress,
    succeeded,
    undetermined,
)
from vast_engine.run_workspace import RunWorkspace
from vast_engine.ssh_transport import Reachability
from vast_engine.state_records import RunRecord


def check_run(access: Access, record: RunRecord) -> RunReport:
    """Return exactly one of the four things that can be said about a run."""
    probe = access.transport.probe(access.target)
    if probe.outcome is not Reachability.READY:
        return undetermined(
            f"instance {access.instance_vast_id} cannot be reached "
            f"({probe.detail}), so what became of run {record.run_id} cannot "
            f"be established from here",
        )
    return check_reachable(access, record)


def check_reachable(access: Access, record: RunRecord) -> RunReport:
    """Judge a run on an instance that is answering, restarts considered first."""
    restarted = restart_since_launch(access, record)
    if restarted is not None:
        return restarted
    return judge(access, RunWorkspace(record.run_id))


def restart_since_launch(access: Access, record: RunRecord) -> RunReport | None:
    """Return why the run is undetermined if the instance may have restarted."""
    if record.restart_marker is None:
        return undetermined(
            f"nothing was recorded of when instance {access.instance_vast_id} "
            f"last started, so a restart since the launch cannot be ruled out",
        )
    marker = current_marker(access)
    if marker is None:
        return undetermined(
            f"instance {access.instance_vast_id} will not say when it last "
            f"started, so a restart since the launch cannot be ruled out",
        )
    if marker != record.restart_marker:
        return undetermined(
            f"instance {access.instance_vast_id} has restarted since run "
            f"{record.run_id} was launched, so what became of it cannot be "
            f"trusted",
        )
    return None


def judge(access: Access, workspace: RunWorkspace) -> RunReport:
    """Judge a run on an instance known not to have restarted under it."""
    status = read_completion(access, workspace)
    if status is not None:
        return concluded(workspace.run_id, status)
    if is_alive(access, workspace):
        return in_progress(f"run {workspace.run_id} is still going")
    return failed(
        f"run {workspace.run_id} left neither a running process nor a record "
        f"of finishing; something ended it before it could say what happened",
    )


def concluded(run_id: str, status: int) -> RunReport:
    """Return success or failure, according to what the run recorded."""
    if status == 0:
        return succeeded(f"run {run_id} finished successfully")
    return failed(f"run {run_id} exited with status {status}", status)
