#!/usr/bin/env python3
# Build one real report about the pinned instance for the inventory tests.
"""Disposable installations and scripted provider answers; nothing is started."""

from dataclasses import replace
from typing import TYPE_CHECKING

from common_ssh_report_support import info
from report_inventory_rows import batch
from report_inventory_support import Script
from retrieval_support import KEY_PATH

from compute_ops.core.reports.report_links import ConnectionSetup
from compute_ops.core.reports.report_service import build_report
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from pathlib import Path

    from retrieval_support import Pinned

    from compute_ops.core.reports.report_recovery_types import RecoveryReport


def report_on(
    held: Pinned, key: Path = KEY_PATH, label: str | None = None
) -> RecoveryReport:
    """Report the pinned instance, listed under its own label unless given one."""
    row = info(held.identity)
    row = replace(row, label=label or held.instance.target.label)
    script = Script("vast", held.bound.account, batch(row))
    setup = ConnectionSetup(key, held.lookup.reader)
    tool = DEFAULT_TOOL_IDENTITY
    return build_report(held.bound.root, (script.source(),), tool, connections=setup)
