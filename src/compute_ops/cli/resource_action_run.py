#!/usr/bin/env python3
# Imported by the resource command runners after Click has parsed their arguments.
"""Resolve only the chosen operation's settings and report library refusals."""

import sqlite3
from contextlib import contextmanager
from typing import TYPE_CHECKING, cast

import click

from compute_ops import types
from compute_ops.cli.action_session import opened_session
from compute_ops.cli.damaged_record_text import database_failure
from compute_ops.cli.marketplace import read_inputs
from compute_ops.cli.marketplace_errors import refusals
from compute_ops.cli.resource_action_host import live_resource_host
from compute_ops.config.state_inputs import resolve_state
from compute_ops.config.state_selection import StateRequest
from compute_ops.core.reports.report_text import line_safe

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from compute_ops.api import VastSession
    from compute_ops.cli.resource_action_host import ResourceHost
    from compute_ops.config.effective_values import Inputs
    from compute_ops.config.provider_reads import ProviderReads
    from compute_ops.config.state_inputs import StateInputs
    from compute_ops.config.state_selection import StateOperation

_REFUSALS = (
    types.StateError,
    types.AdoptionDeclinedError,
    types.CandidateStandsError,
    types.ConfirmationRequiredError,
    types.DestructionDeclinedError,
    types.FingerprintError,
    types.ForgetDeclinedError,
    types.LiveMatchError,
    types.NativeIdError,
    types.NothingRecordedError,
    types.PresenceUnknownError,
    types.RefusedError,
    types.SettlementDeclinedError,
    types.StillOnAccountError,
    types.TargetGoneError,
    types.UnverifiedAbsenceError,
    types.VastApiError,
)


@contextmanager
def reported() -> Iterator[None]:
    """Turn every expected refusal into one safe line and exit status 1."""
    with refusals(frozenset()):
        try:
            yield
        except _REFUSALS as error:
            raise click.ClickException(line_safe(error)) from None
        except sqlite3.Error as error:
            raise click.ClickException(database_failure(error)) from None


def loaded(
    host: Callable[[], ResourceHost] | None, config_file: Path | None
) -> tuple[ResourceHost, Inputs]:
    """Compose the machine and read the selected settings file once."""
    machine = (host or live_resource_host)()
    return machine, read_inputs(machine.session.market, config_file, {})


def settings(
    inputs: Inputs,
    operation: StateOperation,
    provider: str,
    *,
    saved_budget: bool = False,
) -> StateInputs:
    """Validate what this operation needs before credentials or the network."""
    request = StateRequest(operation, provider, saved_delete_budget=saved_budget)
    return resolve_state(inputs, request)


@contextmanager
def opened(
    machine: ResourceHost, found: StateInputs, provider: str
) -> Iterator[VastSession]:
    """Open the one session the operation's target provider needs."""
    access = cast("ProviderReads", found.reads).access[provider]
    with opened_session(machine.session, found.state_dir, access) as session:
        yield session
