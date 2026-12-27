#!/usr/bin/env python3
# Imported by compute_ops.cli.setup_check once the command line has been parsed.
"""Run every setup check and list each outcome on its own line."""

from typing import TYPE_CHECKING

from compute_ops.cli.marketplace import live_host
from compute_ops.cli.marketplace_errors import refusals
from compute_ops.cli.setup_state import check_state_directory
from compute_ops.core.check_results import CheckStatus
from compute_ops.core.reports.report_text import line_safe
from compute_ops.providers.vast.setup_check import run_checks

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.cli.marketplace import Host


def run_setup_check(
    host: Callable[[], Host] | None, config_file: Path | None
) -> tuple[str, int]:
    """Return the listing and exit 0 only when every check passed."""
    with refusals(frozenset()):
        machine = (host or live_host)()
        results = run_checks(
            machine.env,
            selected=config_file,
            services=machine.services,
            check_state=check_state_directory,
        )
    # Provider names come from the configuration file, so escape whole lines.
    text = "\n".join(
        line_safe(f"{item.status.value}: {item.name}: {item.detail}")
        for item in results
    )
    return text, int(any(item.status is not CheckStatus.OK for item in results))
