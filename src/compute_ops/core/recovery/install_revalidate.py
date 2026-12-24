#!/usr/bin/env python3
# Re-read the outgoing tree under the writer and stop on any difference.
"""A change returns a typed result; consent is never silently asked again."""

from typing import TYPE_CHECKING

from compute_ops.core.recovery.install_admit import same_source
from compute_ops.core.recovery.install_kinds import Difference
from compute_ops.core.recovery.install_progress import read_interventions
from compute_ops.core.recovery.install_results import Changed
from compute_ops.core.recovery.install_root import RootKind, root_identity, siblings
from compute_ops.core.recovery.install_stop import StoppedError
from compute_ops.core.recovery.preflight_compare import compare
from compute_ops.core.recovery.preflight_outgoing import capture_outgoing
from compute_ops.core.state.layout_entries import is_reserved

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.recovery.install_admit import Admitted
    from compute_ops.core.recovery.install_view import Seen
    from compute_ops.core.recovery.preflight_types import Outgoing
    from compute_ops.core.state.locks import WriterLock


def _changed(before: Outgoing, after: Outgoing, admitted: Admitted) -> StoppedError:
    found = compare(after.exposure, admitted.incoming, admitted.ended)
    if found.blocked:
        difference = Difference.BLOCKER
    elif after.exposure.recovery != before.exposure.recovery:
        difference = Difference.PROGRESS
    else:
        difference = Difference.OUTGOING
    return StoppedError(Changed(difference=difference, comparison=found))


def _same_progress(owner: WriterLock, fresh: Outgoing, seen: Seen) -> bool:
    """Compare the recorded resolutions again when a recovery is pending."""
    stamp = fresh.exposure.stamp
    if fresh.exposure.recovery is None or stamp is None:
        return True
    return read_interventions(owner, stamp) == seen.interventions


def _same_siblings(root: Path, seen: Seen) -> bool:
    """Compare the unreserved entries beside ``active``; ours are not counted."""
    now = {path for path in siblings(root) if not is_reserved(path.name)}
    return now == {path for path in seen.preserved if not is_reserved(path.name)}


def revalidate(
    owner: WriterLock, seen: Seen, admitted: Admitted, source: Path
) -> Outgoing:
    """Require source, root, namespace, gaps and progress to equal the preview."""
    if not same_source(source, admitted):
        raise StoppedError(Changed(difference=Difference.SOURCE, comparison=None))
    if seen.identity is not None and root_identity(owner.root) != seen.identity:
        raise StoppedError(Changed(difference=Difference.ROOT, comparison=None))
    if owner.root != seen.root or not _same_siblings(owner.root, seen):
        raise StoppedError(Changed(difference=Difference.ROOT, comparison=None))
    fresh = capture_outgoing(owner)
    if fresh != seen.outgoing:
        raise _changed(seen.outgoing, fresh, admitted)
    if not _same_progress(owner, fresh, seen):
        raise StoppedError(Changed(difference=Difference.PROGRESS, comparison=None))
    return fresh


def require_same_root(seen: Seen, root: Path) -> None:
    """Before any writer is created, require an absent or empty root unchanged."""
    if seen.kind is not RootKind.LOCKED and root_identity(root) != seen.identity:
        raise StoppedError(Changed(difference=Difference.ROOT, comparison=None))
