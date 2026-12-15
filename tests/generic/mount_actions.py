#!/usr/bin/env python3
# Define the supported operations that must refuse a managed mount crossing.
"""Each action uses a public entry point and returns a short, comparable result."""

from typing import TYPE_CHECKING

from mount_prepare import OPERATION
from publication_support import storage

from vast_engine.state.installation import installation
from vast_engine.state.installation_probe import inspect_installation
from vast_engine.state.locks import writer
from vast_engine.state.operation_locks import remove_idle
from vast_engine.state.operation_probe import probe
from vast_engine.state.publication import finish_publication

if TYPE_CHECKING:
    from pathlib import Path


def exclusive(root: Path) -> str:
    """Acquire the process-wide writer through its supported entry point."""
    with writer(root):
        return "ok"


def grant(root: Path) -> str:
    """Obtain a local installation grant, which pins all required children."""
    with installation(root):
        return "ok"


def inspect(root: Path) -> str:
    """Use the guarded diagnostic path rather than a writer or grant."""
    inspect_installation(root)
    return "ok"


def database(root: Path) -> str:
    """Check SQLite names by metadata only, then report the validated name."""
    with installation(root) as tree:
        return tree.path.name


def pin(root: Path) -> str:
    """Read comparable pin evidence, not a host-key decision."""
    with installation(root) as tree:
        tree.pin(1)
        return "ok"


def liveness(root: Path) -> str:
    """Report operation liveness evidence without a writer."""
    with installation(root) as tree:
        return probe(tree, OPERATION).name


def retire(root: Path) -> str:
    """Attempt idle-lock retirement, which must never unlink through a crossing."""
    with writer(root) as owner, installation(root, owner, exclusive=True) as tree:
        return str(remove_idle(tree, OPERATION))


def disposal(root: Path) -> str:
    """Resume a switched exchange and dispose of its predecessor."""
    with writer(root) as owner:
        finish_publication(owner, storage(root.parent))
        return "ok"
