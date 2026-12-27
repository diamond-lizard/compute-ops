#!/usr/bin/env python3
# Imported by compute_ops.cli.setup_run for the state directory line.
"""Tell, without creating anything, whether state can be used or created."""

import os
from typing import TYPE_CHECKING

from compute_ops.api_storage import DurableStorage, qualified_storage
from compute_ops.cli.durable_ancestor import durable_ancestor
from compute_ops.cli.shown_storage import spelled_path
from compute_ops.core.check_results import STATE_DIRECTORY, failed, passed
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout import Status
from compute_ops.core.state.restore_anchor import require_anchored
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.sqlite_runtime import require_runtime
from compute_ops.core.state.state_root import real_root
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.check_results import CheckResult


def check_state_directory(configured: Path) -> CheckResult:
    """Report on the state directory that ``configured`` leads to; create nothing.

    Existing state is opened as a report opens it. Its individual records, its
    account and the filesystem operations of a first publication are not tested.
    A path which cannot name a file fails here like any other unusable one.
    """
    place = None
    try:
        root = real_root(configured)
        spelled = spelled_path(configured)
        place = str(root)
        if spelled != root:
            place += f" (state_dir names {spelled}, which leads there through a link)"
        return _inspected(root, place)
    except (OSError, StateError, ValueError) as error:
        if place is not None:
            reason = f"{place}: {error}"
        elif isinstance(error, ValueError):
            reason = (
                f"Cannot use state directory {configured}: "
                "it holds a character which no path can have"
            )
        else:
            reason = str(error)
        return failed(STATE_DIRECTORY, reason)


def _inspected(root: Path, place: str) -> CheckResult:
    found = inspect_installation(root)
    status = found.layout.status
    if status is Status.ABSENT:
        return _absent(root, place)
    if status is not Status.MANAGED:
        # Raises, with the reason every other command gives for this layout.
        found.layout.require_active(root, None)
    if found.recovery is not None:
        command = f"{DEFAULT_TOOL_IDENTITY.command_name} restore-state --resume"
        detail = f"{place}: restoration recovery is active; `{command}` reassesses it"
        return failed(STATE_DIRECTORY, detail)
    detail = (
        f"{place}: the state database opens and no recovery is pending; this check "
        "does not read individual records or compare their Vast account with your "
        "API key"
    )
    return passed(STATE_DIRECTORY, detail)


def _absent(root: Path, place: str) -> CheckResult:
    """Repeat what a first use refuses, as far as it can without writing."""
    ancestor = durable_ancestor(root, native_filesystem())
    require_anchored(root, qualified_storage(DurableStorage(ancestor.path)))
    require_runtime()
    nearest = next(path for path in (root, *root.parents) if path.is_dir())
    if not os.access(nearest, os.W_OK | os.X_OK):
        detail = (
            f"{place}: no records found there, "
            f"and you cannot create entries in {nearest}"
        )
        return failed(STATE_DIRECTORY, detail)
    detail = (
        f"{place}: no records found there; new ones can be created. If you have "
        "rented or adopted anything with this program before, check state_dir and "
        "that the disk is mounted. The last test of the filesystem runs only when "
        "records are created"
    )
    if ancestor.requires_declaration:
        detail += (
            ". The first use will also ask you to declare that this storage's own "
            "directory entry survives a crash"
        )
    return passed(STATE_DIRECTORY, detail)
