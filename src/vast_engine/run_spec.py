"""What one run is: a command, somewhere to run it, and what it should produce.

Deliberately ignorant of what the command does. Everything specific to the
program being run --- which arguments mean inputs, which mean outputs --- is
assembled by whatever knows about that program and arrives here as a command
string and a plain record of what was asked for.

The volume's mount path is here so that a run can be refused before it starts
if anything it would write would land on the volume, which holds the Python
environment and the cached weights and nothing belonging to any single run.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

from vast_engine.run_workspace import RunWorkspace


@dataclass(frozen=True)
class RunSpec:
    """What to run, where to run it, and what it was asked to produce."""

    command: str
    working_dir: str
    log_path: str | None = None
    requested: Mapping[str, object] = field(default_factory=dict)
    volume_mount_path: str | None = None


def log_path(workspace: RunWorkspace, spec: RunSpec) -> str:
    """Return where this run's output is collected.

    A run that says nothing about where its output should go gets a log beside
    the rest of its bookkeeping, which is on the instance's own storage.
    """
    return spec.log_path or workspace.log
