"""Staging a run's input files onto the instance, where no run collides.

Every file a caller hands over lands in the staging directory of one run's
own workspace. The workspace is named for the run, so two runs on the same
instance can never write over each other's inputs --- collision safety comes
from that per-run directory rather than from any naming rule callers have to
observe. Nothing here knows or cares what any file is for: which files a
program needs, and by what names it expects them, belong to the layer that
knows that program.

The destination paths are checked against the persistent volume before
anything is copied, for the same reason a run's bookkeeping is: nothing
belonging to one run belongs on a volume that outlives it.
"""

from collections.abc import Mapping
from pathlib import Path

from vast_engine.instance_access import Access
from vast_engine.run_workspace import RunWorkspace, refuse_paths_on_volume


class StageError(Exception):
    """One of a run's input files could not be copied onto the instance."""


def staged_path(workspace: RunWorkspace, name: str, source: str) -> str:
    """Return where one staged file will sit inside the run's workspace.

    The file keeps its own extension. A staged name is a role, not a
    filename, but programs on the instance routinely route on extensions
    --- an audio validator is the case in point --- and the source's
    suffix costs nothing to carry along.
    """
    return f"{workspace.base}/staged/{name}{Path(source).suffix}"


def stage_files(
    access: Access,
    workspace: RunWorkspace,
    files: Mapping[str, str],
    volume_mount_path: str | None = None,
) -> Mapping[str, str]:
    """Copy named files into this run's workspace and report where they are.

    ``files`` maps each file's name within the run to its path on the
    operator's own machine; the mapping returned gives each name's absolute
    location on the instance, ready to be built into the command that runs.
    An empty set of files stages nothing and returns nothing, which is how a
    caller lets an operator who staged files some other way skip this.
    """
    if not files:
        return {}
    destinations = {
        name: staged_path(workspace, name, source)
        for name, source in files.items()
    }
    refuse_paths_on_volume(destinations.values(), volume_mount_path)
    make_room(access, workspace)
    for name, source in files.items():
        copy_one(access, source, destinations[name])
    return destinations


def make_room(access: Access, workspace: RunWorkspace) -> None:
    """Create the run's staging directory before anything is copied into it."""
    made = access.transport.run(
        access.target,
        f"mkdir -p '{workspace.base}/staged'",
    )
    if made.status != 0:
        raise StageError(made.stderr.strip() or "could not create staging area")


def copy_one(access: Access, source: str, destination: str) -> None:
    """Copy one file from the operator's machine onto the instance."""
    access.transport.upload(access.target, Path(source), destination)
