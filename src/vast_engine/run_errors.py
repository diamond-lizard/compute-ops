"""Everything that can go wrong around a launched run.

Kept together, and apart from the mechanics, so that a caller can name exactly
what it means to handle without importing the machinery that raises it.
"""


class RestartMarkerUnavailableError(Exception):
    """Raised when an instance will not say when it last started.

    Refusing to launch is deliberate. Without this marker, a restart during the
    run could never be detected afterwards, and every outcome reported for that
    run would carry a confidence nothing supports.
    """

    def __init__(self, instance_vast_id: int, detail: str = "") -> None:
        """Record which instance would not answer, and what it said instead."""
        self.instance_vast_id = instance_vast_id
        said = f": {detail}" if detail else ""
        message = (
            f"instance {instance_vast_id} would not say when it last started"
            f"{said}. Nothing has been launched: a run whose outcome could "
            f"never be trusted afterwards is worse than no run at all"
        )
        super().__init__(message)


class RunLaunchError(Exception):
    """Raised when a run could not be started on the instance at all."""

    def __init__(self, run_id: str, instance_vast_id: int, detail: str = "") -> None:
        """Record which run, on which instance, and what went wrong."""
        self.run_id = run_id
        self.instance_vast_id = instance_vast_id
        said = f": {detail}" if detail else ""
        message = (
            f"run {run_id} could not be started on instance {instance_vast_id}"
            f"{said}. Its record has been kept, so checking its outcome will "
            f"say plainly that it never ran"
        )
        super().__init__(message)


class UnknownRunError(Exception):
    """Raised when a run identifier has no local record."""

    def __init__(self, run_id: str) -> None:
        """Record which run could not be found."""
        self.run_id = run_id
        message = f"no record of run {run_id} in this workflow"
        super().__init__(message)


class NoRunsRecordedError(Exception):
    """Raised when the most recent run is asked for and there has been none."""

    def __init__(self) -> None:
        """Say that this workflow has launched nothing yet."""
        message = "no runs have been recorded for this workflow"
        super().__init__(message)
