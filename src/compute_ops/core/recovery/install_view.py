#!/usr/bin/env python3
# Read the outgoing tree for display under the writer; imported, never run.
"""A root without a writer holds no state; a locked one is read, never changed."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.recovery.install_footprint import capture_footprint
from compute_ops.core.recovery.install_progress import read_interventions
from compute_ops.core.recovery.install_root import RootKind, root_identity, siblings
from compute_ops.core.recovery.preflight_gaps import unseen
from compute_ops.core.recovery.preflight_outgoing import capture_outgoing
from compute_ops.core.recovery.preflight_types import Outgoing
from compute_ops.core.state.layout import Status
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.recovery.install_disclosure import Intervention
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.publication_context import Destination, Storage
    from compute_ops.core.state.restore_witness import Uninspected


@dataclass(frozen=True, slots=True, kw_only=True)
class Seen:
    """What the preview read: the verdict, the shown witness and the root inode."""

    kind: RootKind
    outgoing: Outgoing
    uninspected: Uninspected | None
    destination: Destination | None
    root: Path
    preserved: tuple[Path, ...]
    interventions: tuple[Intervention, ...]
    identity: tuple[int, int] | None


def _locked(owner: WriterLock, storage: Storage) -> Seen:
    outgoing = capture_outgoing(owner)
    shown, place = capture_footprint(owner, storage, outgoing)
    exposure = outgoing.exposure
    steps: tuple[Intervention, ...] = ()
    if exposure.recovery is not None and exposure.stamp is not None:
        steps = read_interventions(owner, exposure.stamp)
    return Seen(
        kind=RootKind.LOCKED,
        outgoing=outgoing,
        uninspected=shown,
        destination=place,
        root=owner.root,
        preserved=siblings(owner.root),
        interventions=steps,
        identity=root_identity(owner.root),
    )


def preview_outgoing(root: Path, storage: Storage, kind: RootKind) -> Seen:
    """Read the outgoing tree for display; nothing is created or written."""
    if kind is RootKind.LOCKED:
        with writer(root, create=False, inputs=storage) as owner:
            return _locked(owner, storage)
    canonical = root.resolve()
    return Seen(
        kind=kind,
        outgoing=Outgoing(status=Status.ABSENT, exposure=unseen()),
        uninspected=None,
        destination=None,
        root=canonical,
        preserved=siblings(canonical),
        interventions=(),
        identity=root_identity(root),
    )
