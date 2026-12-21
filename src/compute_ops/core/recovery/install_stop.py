#!/usr/bin/env python3
# Carry a finished restoration result out of nested steps; imported, never run.
"""A stop is control flow inside this package; the public call returns its result."""

from contextlib import contextmanager
from typing import TYPE_CHECKING, Final

from compute_ops.core.recovery.install_kinds import RefusalKind
from compute_ops.core.recovery.install_results import Refused
from compute_ops.core.state.locks import WriterBusyError
from compute_ops.core.state.restore_verify_errors import IncompatibleBackupError
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from compute_ops.core.recovery.install_disclosure import InstallPreview
    from compute_ops.core.recovery.install_results import InstallResult
    from compute_ops.core.state.restore_stage_types import StagedRestore


class StoppedError(Exception):
    """Hold the result a nested step finished with."""

    def __init__(self, result: InstallResult) -> None:
        """Keep the result for the public call to return."""
        super().__init__(type(result).__name__)
        self.result = result


def refused(
    kind: RefusalKind,
    reason: str,
    path: Path | None = None,
    preview: InstallPreview | None = None,
) -> StoppedError:
    """Build a refusal that names the path and keeps any shown blocker data."""
    return StoppedError(Refused(kind=kind, reason=reason, path=path, preview=preview))


KEPT: Final = "the unpublished stage is kept"


def kept(root: Path, staged: StagedRestore, reason: str) -> StoppedError:
    """Refuse as a staging failure naming the exact unpublished stage path."""
    return refused(RefusalKind.STAGING, reason, root / staged.stage.name)


@contextmanager
def refusing(kind: RefusalKind, path: Path | None = None) -> Iterator[None]:
    """Turn safe-state failures into a typed refusal; never hide other faults."""
    try:
        yield
    except WriterBusyError as error:
        raise refused(RefusalKind.BUSY, str(error), path) from error
    except IncompatibleBackupError as error:
        raise refused(RefusalKind.INCOMPATIBLE_BACKUP, str(error), path) from error
    except StateError as error:
        raise refused(kind, str(error), path) from error
    except OSError as error:
        reason = "Cannot access the state safely; check access and layout"
        raise refused(kind, reason, path) from error
