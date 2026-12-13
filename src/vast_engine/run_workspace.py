"""Where a launched run's bookkeeping lives on the instance.

Everything this leaves behind --- the log, the liveness marker, the completion
record, the restart marker --- goes on the instance's own disk, which is wiped
along with the instance. None of it may go on the persistent volume: that
volume holds the Python environment and the cached weights alone, and a restart
marker kept there would outlive the very restart it exists to detect.

The root is a directory of the system's own rather than anywhere under a shared
temporary directory, so that nothing else on the instance can have created a
run's directory first and be waiting there for what gets written into it.

Each run gets a directory of its own, named for the run. Two runs launched on
one instance therefore never write over each other's record of what happened.
"""

from collections.abc import Iterable
from dataclasses import dataclass

RUNS_ROOT = "/var/lib/speakjump-ops/runs"


@dataclass(frozen=True)
class RunWorkspace:
    """The files one run keeps on the instance it was launched on."""

    run_id: str

    @property
    def base(self) -> str:
        """Return the directory holding everything belonging to this run."""
        return f"{RUNS_ROOT}/{self.run_id}"

    @property
    def log(self) -> str:
        """Return where the run's own output is collected."""
        return f"{self.base}/log"

    @property
    def status(self) -> str:
        """Return the completion record, written on every exit path."""
        return f"{self.base}/status"

    @property
    def pid(self) -> str:
        """Return the liveness marker, present only while the run is running."""
        return f"{self.base}/pid"

    @property
    def marker(self) -> str:
        """Return the instance's restart marker, as it was at launch."""
        return f"{self.base}/marker"

    @property
    def paths(self) -> tuple[str, ...]:
        """Return every path this run writes to, for checking where they land."""
        return (self.base, self.log, self.status, self.pid, self.marker)


class RunPathOnVolumeError(Exception):
    """Raised when a run would write to the persistent volume."""

    def __init__(self, path: str, mount_path: str) -> None:
        """Record what would have been written, and where the volume is."""
        self.path = path
        self.mount_path = mount_path
        message = (
            f"{path} is on the persistent volume mounted at {mount_path}. A "
            f"run's own files belong on the instance, where they disappear "
            f"with it; the volume holds only the Python environment and the "
            f"cached weights"
        )
        super().__init__(message)


def is_on_volume(path: str, mount_path: str) -> bool:
    """Return whether a path lies on the volume mounted at a given place."""
    root = mount_path.rstrip("/")
    return bool(root) and (path == root or path.startswith(f"{root}/"))


def refuse_paths_on_volume(paths: Iterable[str], mount_path: str | None) -> None:
    """Object to any path that would put a run's bookkeeping on the volume.

    Checked before anything is launched rather than discovered afterwards, when
    the offending file would already be sitting on a volume outliving the run.
    """
    if mount_path is None:
        return
    for path in paths:
        if is_on_volume(path, mount_path):
            raise RunPathOnVolumeError(path, mount_path)
