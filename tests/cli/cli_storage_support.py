#!/usr/bin/env python3
# Imported by the storage consent tests, which run with make pytest.
"""Look up and render a storage location the way the commands do."""

from typing import TYPE_CHECKING

from compute_ops.cli.durable_ancestor import durable_ancestor
from compute_ops.cli.storage_text import storage_notice
from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.state.filesystem import native_filesystem

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.cli.durable_ancestor import DurableAncestor

DECLARES = "Answering yes also declares"


def looked_up(root: Path) -> DurableAncestor:
    """Look above ``root`` as the commands do, before they run."""
    return durable_ancestor(root, native_filesystem())


def printed(shown: DurableAncestor) -> str:
    """Return the notice as a terminal must receive it."""
    return "\n".join(map(line_safe, storage_notice(shown)))
