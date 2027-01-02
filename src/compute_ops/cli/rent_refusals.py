#!/usr/bin/env python3
# Imported by compute_ops.cli.rent_run around the whole rental.
"""Turn lifecycle refusals into Click errors and keep the interruption notice."""

import sqlite3
from contextlib import contextmanager
from typing import TYPE_CHECKING

import click

from compute_ops.core.state.damaged_record import DamagedRecordError
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.vast.ssh_access import SshKeyUnusableError
from compute_ops.types import (
    CandidateStandsError,
    ConfirmationRequiredError,
    FingerprintError,
    LiveMatchError,
    PresenceUnknownError,
    RefusedError,
    SelectionError,
    SshError,
    StateError,
    UnverifiedAbsenceError,
    UnverifiedPinError,
    VastApiError,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

_COMMAND = DEFAULT_TOOL_IDENTITY.command_name
INTERRUPTED = (
    "rent-instance was interrupted. Anything already created may still be "
    f"billing: check `{_COMMAND} status`. The next rent-instance rechecks "
    "unfinished rentals before it rents."
)
DAMAGED = (
    "Resources recorded here may still exist and be billing; check the Vast console."
)


@contextmanager
def stops() -> Iterator[None]:
    """Report a refused or stopped rental as exit 1."""
    try:
        yield
    except DamagedRecordError as error:
        message = f"{error}. {DAMAGED}"
        raise click.ClickException(message) from None
    except (
        CandidateStandsError,
        ConfirmationRequiredError,
        FingerprintError,
        LiveMatchError,
        PresenceUnknownError,
        RefusedError,
        SelectionError,
        SshError,
        SshKeyUnusableError,
        StateError,
        UnverifiedAbsenceError,
        UnverifiedPinError,
        ValueError,
    ) as error:
        raise click.ClickException(str(error)) from None
    except VastApiError as error:
        cause = error.provider_failure.cause.value
        message = f"the provider call failed ({cause})"
        raise click.ClickException(message) from None
    except sqlite3.Error as error:
        message = f"State database operation failed: {error}"
        raise click.ClickException(message) from None


@contextmanager
def noted() -> Iterator[None]:
    """Keep under a worded refusal what was noted on the error behind it."""
    try:
        yield
    except click.ClickException as refusal:
        if not (notes := getattr(refusal.__context__, "__notes__", ())):
            raise
        message = "\n".join([refusal.message, *notes])
        raise click.ClickException(message) from None


@contextmanager
def interruption_notice() -> Iterator[None]:
    """Attach what an interrupted rental may have left to the interrupt itself."""
    try:
        yield
    except KeyboardInterrupt as interrupted:
        interrupted.add_note(INTERRUPTED)
        raise
