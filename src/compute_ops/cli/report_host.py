#!/usr/bin/env python3
# Imported by compute_ops.cli.report_run once the command line has been parsed.
"""Supply what a report borrows from the machine, the account verifier included."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from compute_ops.cli.marketplace import live_host
from compute_ops.cli.report_sources import opened_scopes
from compute_ops.core.clock import utc_microseconds
from compute_ops.core.command_runner import run_command
from compute_ops.providers.vast.account_access import personal_account_verifier

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.cli.marketplace import Host
    from compute_ops.cli.report_scope_ports import ScopeOpener
    from compute_ops.core.command_runner import CommandRunner
    from compute_ops.providers.vast.checked_connection import AccountVerifier


@dataclass(frozen=True, slots=True)
class ReportHost:
    """Provider services, account proof, local commands, clock and inventory scopes."""

    market: Host
    verify: AccountVerifier
    run: CommandRunner
    now: Callable[[], datetime]
    scopes: ScopeOpener


def live_report_host() -> ReportHost:
    """Use this process, ``pass``, HTTPS, local commands and the UTC clock."""
    return ReportHost(
        live_host(),
        personal_account_verifier(utc_microseconds),
        run_command,
        lambda: datetime.now(UTC),
        opened_scopes,
    )
