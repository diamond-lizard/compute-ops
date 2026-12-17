#!/usr/bin/env python3
# Classify backed-up pins for a restore stage; none is ever installed.
"""No trusted endpoint proof exists here, so no pin file becomes trust."""

from contextlib import ExitStack
from typing import TYPE_CHECKING, Literal

from vast_engine.state.backup_snapshot_evidence import SnapshotMismatchError
from vast_engine.state.publication_files import pin_inventory
from vast_engine.state.publication_tree import pin

if TYPE_CHECKING:
    from vast_engine.state.backup_manifest import BackupManifest
    from vast_engine.state.backup_manifest_records import PinRecord
    from vast_engine.state.publication_io import Publication
    from vast_engine.state.publication_seal import Pins
    from vast_engine.state.publication_stage import Stage

type Reason = Literal["discrepant", "unproven"]
type Finding = tuple[str, Reason]


def classify_pins(
    manifest: BackupManifest, pins: tuple[PinRecord, ...]
) -> tuple[Finding, ...]:
    """Report every verified pin as kept out of the stage, and why.

    A pin the manifest flags at capture is ``discrepant``. Any other pin is
    ``unproven``: restoring it would be reuse of trust, which needs a current
    endpoint proof that staging cannot obtain. A discrepancy takes precedence.
    """
    flawed = {d.slot for d in manifest.discrepancies}
    return tuple(
        (pin.slot, "discrepant" if pin.slot in flawed else "unproven") for pin in pins
    )


def require_no_pin_files(job: Publication, stage: Stage) -> Pins:
    """Reread the stage's known-hosts directory; it must hold no file at all."""
    with ExitStack() as stack:
        tree = pin(stack, job, stage.name)
        tree.require_inode(stage.inode)
        seen = pin_inventory(tree)
    if seen:
        message = "Staged known-hosts holds files that no proof supports"
        raise SnapshotMismatchError(message)
    return seen
