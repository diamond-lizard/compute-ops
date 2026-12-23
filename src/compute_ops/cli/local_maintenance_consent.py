#!/usr/bin/env python3
# Imported by compute_ops.cli.local_maintenance_run to ask before an upgrade.
"""Show the exact upgrade and backup destination, then ask at a terminal."""

from typing import TYPE_CHECKING

import click

from compute_ops.core.confirmation import ConfirmationRequiredError, confirmed

if TYPE_CHECKING:
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.maintenance import MigrationPreview


def ask_on_stderr(prompt: str) -> str:
    """Prompt on stderr and read one answer; a closed input answers nothing."""
    click.echo(prompt, nl=False, err=True)
    try:
        return input()
    except EOFError:
        return ""


def confirm_migration(confirmation: Confirmation, preview: MigrationPreview) -> bool:
    """Return the operator's answer about exactly the previewed upgrade.

    Raise a Click error when there is no terminal to ask at.
    """
    summary = (
        f"State database: {preview.database}\n"
        f"Schema version: {preview.source_version} -> {preview.target_version}\n"
        f"Changes: {preview.changes}\n"
        f"Verified backup will be created at: {preview.backup}"
    )
    try:
        return confirmed("migrate the state schema", summary, confirmation)
    except ConfirmationRequiredError:
        message = (
            "Migration needs confirmation and standard input is not a terminal; "
            "nothing was changed. Run migrate-state at a terminal."
        )
        raise click.ClickException(message) from None
