#!/usr/bin/env python3
# Stop a disposable child before a receipt replacement or a stage unlink.
"""Pause before the observed call takes effect so the parent can prove a hold."""

import os
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

from absent_stage_support import prepare_root
from publication_support import publish_copy, storage
from state_support import ACCOUNT

from compute_ops.core.state.layout_entries import RECEIPT, STAGE
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication import ensure_bound, finish_publication
from compute_ops.core.state.publication_receipt import Switch, parse_receipt

if TYPE_CHECKING:
    from multiprocessing.connection import Connection
    from pathlib import Path

    from compute_ops.core.state.transactions import Stamp


@dataclass(slots=True)
class Hold:
    """Signal once at the requested audit event, then wait for termination."""

    root: Path
    phase: str
    pipe: Connection
    stage: tuple[int, int] | None = None

    def audit(self, event: str, args: tuple[object, ...]) -> None:
        """Observe only this disposable child's own calls."""
        if event == "os.rename" and args[1] == RECEIPT:
            receipt = parse_receipt((self.root / str(args[0])).read_bytes())
            kind = receipt.phase.value if isinstance(receipt, Switch) else "stable"
            self._pause(f"replacing-{kind}")
        if event == "os.remove" and self._staged(args[1]):
            self._pause("removing")

    def _staged(self, parent: object) -> bool:
        if self.stage is None or not isinstance(parent, int) or parent < 0:
            return False
        info = os.fstat(parent)
        return (info.st_dev, info.st_ino) == self.stage

    def _pause(self, phase: str) -> None:
        if phase == self.phase:
            self.pipe.send_bytes(phase.encode())
            self.pipe.poll(30)
            raise AssertionError


def tree(root: Path) -> dict[str, bytes | None]:
    """Record every entry and file content below a disposable root."""
    return {
        str(path.relative_to(root)): path.read_bytes() if path.is_file() else None
        for path in sorted(root.rglob("*"))
    }


def publish(root: Path, phase: str, prior: Stamp | None, pipe: Connection) -> None:
    """Interrupt a real first use or copy before one receipt replacement."""
    sys.addaudithook(Hold(root, phase, pipe).audit)
    if prior is None:
        with writer(root, create=True) as owner:
            ensure_bound(owner, storage(root.parent), lambda: ACCOUNT)
    else:
        publish_copy(root, prior, storage(root.parent))


def abandon(root: Path, phase: str, kind: str, pipe: Connection) -> None:
    """Interrupt the real abandonment of a prepared first use or known loss."""
    prepare_root(root, lost=kind == "lost")
    (stage,) = root.glob(f"{STAGE}*")
    info = stage.stat()
    sys.addaudithook(Hold(root, phase, pipe, (info.st_dev, info.st_ino)).audit)
    with writer(root) as owner:
        finish_publication(owner, storage(root.parent))
