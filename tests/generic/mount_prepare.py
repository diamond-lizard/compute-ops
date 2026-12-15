#!/usr/bin/env python3
# Prepare disposable managed state for mount crossing regression cases.
"""Create only names that a case later covers with a real bind mount."""

from typing import TYPE_CHECKING

from installation_support import install
from publication_support import storage
from switch_support import pause_after_switch

from vast_engine.state.installation_files import DATABASE
from vast_engine.state.installation_probe import inspect_installation
from vast_engine.state.operation_ids import lock_name
from vast_engine.state.publication_receipt import Phase
from vast_engine.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

OPERATION = "0123456789ab4def8123456789abcdef"


def lock_file(root: Path) -> Path:
    """Name the idle operation lock created for liveness and retirement cases."""
    return root / "active" / "operations" / lock_name(OPERATION)


def prepare_lock(root: Path) -> None:
    """Create a private idle lock below the active operations directory."""
    lock_file(root).touch(mode=0o600)


def prepare_unrelated(root: Path) -> None:
    """Create a directory outside managed state for the false-positive control."""
    (root.parent / "unrelated").mkdir(mode=0o700)


def sidecar(suffix: str) -> Callable[[Path], None]:
    """Create an empty companion name, which active state permits."""

    def create(root: Path) -> None:
        (root / "active" / (DATABASE + suffix)).touch(mode=0o600)

    return create


def interrupted(root: Path) -> None:
    """Leave a switched exchange whose predecessor still awaits disposal."""
    first = inspect_installation(root).observed
    if first is None:
        message = "Expected an installation before interrupting disposal"
        raise StateError(message)
    pause_after_switch(root, first, storage(root.parent), phase=Phase.SWITCHED)


def fixture(root: Path) -> None:
    """Publish one real installation with a pin before any case preparation."""
    install(root)
